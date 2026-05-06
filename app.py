import os
import sqlite3
from flask import Flask, render_template, request, jsonify, redirect, url_for, send_from_directory
from werkzeug.utils import secure_filename
import pandas as pd
from utils.data_processor import load_dataset, get_basic_stats, get_correlation_matrix, apply_transformations
from utils.ml_engine import run_automl
import json
import joblib

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'data'
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024 # 50 MB
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Database setup
DB_PATH = 'db/automl.db'

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    conn.execute('''
        CREATE TABLE IF NOT EXISTS datasets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            filename TEXT NOT NULL,
            uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.execute('''
        CREATE TABLE IF NOT EXISTS models (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            dataset_id INTEGER NOT NULL,
            problem_type TEXT NOT NULL,
            target_column TEXT NOT NULL,
            best_model_name TEXT NOT NULL,
            metrics TEXT NOT NULL,
            model_filename TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (dataset_id) REFERENCES datasets(id)
        )
    ''')
    conn.commit()
    conn.close()

init_db()

@app.route('/')
def dashboard():
    conn = get_db_connection()
    datasets = conn.execute('SELECT * FROM datasets ORDER BY uploaded_at DESC').fetchall()
    dataset_count = len(datasets)
    models = conn.execute('SELECT * FROM models').fetchall()
    models_count = len(models)
    pipeline_count = conn.execute("SELECT COUNT(*) FROM datasets WHERE name LIKE '%(Processed)%'").fetchone()[0]
    conn.close()
    return render_template('dashboard.html', datasets=datasets, dataset_count=dataset_count, models_count=models_count, pipeline_count=pipeline_count)

@app.route('/upload', methods=['GET', 'POST'])
def data_upload():
    if request.method == 'POST':
        if 'file' not in request.files:
            return jsonify({'error': 'No file part'}), 400
        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'No selected file'}), 400
        
        if file and (file.filename.endswith('.csv') or file.filename.endswith('.xlsx')):
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
            
            name = request.form.get('name', filename)
            
            conn = get_db_connection()
            conn.execute('INSERT INTO datasets (name, filename) VALUES (?, ?)', (name, filename))
            conn.commit()
            conn.close()
            
            return jsonify({'success': True, 'message': 'File uploaded successfully'})
            
        return jsonify({'error': 'Invalid file format. Only CSV and Excel are supported.'}), 400
        
    return render_template('data_upload.html')

@app.route('/dataset/<int:dataset_id>/preview')
def dataset_preview(dataset_id):
    conn = get_db_connection()
    dataset = conn.execute('SELECT * FROM datasets WHERE id = ?', (dataset_id,)).fetchone()
    conn.close()
    
    if not dataset:
        return jsonify({'error': 'Dataset not found'}), 404
        
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], dataset['filename'])
    try:
        if filepath.endswith('.csv'):
            df = pd.read_csv(filepath)
        else:
            df = pd.read_excel(filepath)
            
        columns = df.columns.tolist()
        dtypes = df.dtypes.astype(str).to_dict()
        preview_data = df.head(50).fillna('NaN').to_dict(orient='records')
        
        return jsonify({
            'columns': columns,
            'dtypes': dtypes,
            'data': preview_data,
            'total_rows': df.shape[0],
            'total_cols': df.shape[1]
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/dataset/<int:dataset_id>/process', methods=['GET', 'POST'])
def data_processing(dataset_id):
    conn = get_db_connection()
    dataset = conn.execute('SELECT * FROM datasets WHERE id = ?', (dataset_id,)).fetchone()
    conn.close()
    
    if not dataset:
        return jsonify({'error': 'Dataset not found'}), 404
        
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], dataset['filename'])
    
    if request.method == 'POST':
        data = request.json
        transformations = data.get('transformations', [])
        
        try:
            df = load_dataset(filepath)
            df_transformed = apply_transformations(df, transformations)
            
            # Save transformed dataset
            new_filename = f"processed_{dataset['id']}_{dataset['filename']}"
            new_filepath = os.path.join(app.config['UPLOAD_FOLDER'], new_filename)
            
            if new_filename.endswith('.csv'):
                df_transformed.to_csv(new_filepath, index=False)
            else:
                df_transformed.to_excel(new_filepath, index=False)
                
            # Update DB with new dataset
            new_name = f"{dataset['name']} (Processed)"
            conn = get_db_connection()
            cursor = conn.execute('INSERT INTO datasets (name, filename) VALUES (?, ?)', (new_name, new_filename))
            new_id = cursor.lastrowid
            conn.commit()
            conn.close()
            
            return jsonify({'success': True, 'new_dataset_id': new_id})
        except Exception as e:
            return jsonify({'error': str(e)}), 500
            
    # GET request: load EDA
    try:
        df = load_dataset(filepath)
        stats = get_basic_stats(df)
        corr = get_correlation_matrix(df)
        columns = df.columns.tolist()
        return render_template('data_processing.html', dataset=dataset, stats=stats, corr=corr, columns=columns)
    except Exception as e:
        return f"Error loading dataset for processing: {e}", 500

@app.route('/dataset/<int:dataset_id>/target_relations', methods=['GET'])
def target_relations_api(dataset_id):
    conn = get_db_connection()
    dataset = conn.execute('SELECT * FROM datasets WHERE id = ?', (dataset_id,)).fetchone()
    conn.close()
    if not dataset:
        return jsonify({'error': 'Dataset not found'}), 404
        
    target_col = request.args.get('target')
    if not target_col:
        return jsonify({'error': 'No target column specified'}), 400
        
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], dataset['filename'])
    try:
        df = load_dataset(filepath)
        if target_col not in df.columns:
            return jsonify({'error': 'Target column not found in dataset'}), 400
            
        # Downsample to maximum 300 points for charting performance in browser
        df_sample = df.dropna(subset=[target_col]).sample(n=min(len(df), 300), random_state=42)
        
        # We'll return x and y values for numeric features
        numeric_cols = df_sample.select_dtypes(include=['number']).columns.tolist()
        if target_col in numeric_cols:
            numeric_cols.remove(target_col)
            
        graphs_data = []
        for col in numeric_cols:
            points = df_sample[[col, target_col]].dropna().to_dict(orient='records')
            graphs_data.append({
                'feature': col,
                'target': target_col,
                'data': points
            })
            
        return jsonify({'success': True, 'graphs': graphs_data})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/dataset/<int:dataset_id>/automl', methods=['GET', 'POST'])
def auto_ml(dataset_id):
    conn = get_db_connection()
    dataset = conn.execute('SELECT * FROM datasets WHERE id = ?', (dataset_id,)).fetchone()
    conn.close()
    if not dataset:
        return jsonify({'error': 'Dataset not found'}), 404
        
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], dataset['filename'])
    
    if request.method == 'POST':
        data = request.json
        target = data.get('target')
        features = data.get('features', [])
        problem_type = data.get('problem_type')
        models_to_train = data.get('models', [])
        use_optuna = data.get('use_optuna', False)
        
        try:
            df = load_dataset(filepath)
            res = run_automl(df, target, features, problem_type, models_to_train, use_optuna)
            
            if res['best_model_obj'] is None:
                return jsonify({'error': 'No model could be trained.'}), 400
                
            # Save the best model
            os.makedirs('models', exist_ok=True)
            model_filename = f"model_ds{dataset_id}_{res['best_model_name'].replace(' ', '_').replace('/', '_')}.joblib"
            model_path = os.path.join('models', model_filename)
            joblib.dump(res['best_model_obj'], model_path)
            
            # Save to DB
            conn = get_db_connection()
            cursor = conn.execute('''
                INSERT INTO models (dataset_id, problem_type, target_column, best_model_name, metrics, model_filename)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (dataset_id, problem_type, target, res['best_model_name'], json.dumps(res['results']), model_filename))
            model_id = cursor.lastrowid
            conn.commit()
            conn.close()
            
            return jsonify({'success': True, 'model_id': model_id, 'details': res['results'][res['best_model_name']], 'best_model': res['best_model_name']})
        except Exception as e:
            return jsonify({'error': str(e)}), 500
            
    # GET request: load Auto ML Setup Form
    try:
        df = load_dataset(filepath)
        columns = df.columns.tolist()
        return render_template('auto_ml.html', dataset=dataset, columns=columns)
    except Exception as e:
        return f"Error loading dataset: {e}", 500

@app.route('/deployment')
def deployment():
    conn = get_db_connection()
    models = conn.execute('''
        SELECT m.*, d.name as dataset_name 
        FROM models m 
        JOIN datasets d ON m.dataset_id = d.id 
        ORDER BY m.created_at DESC
    ''').fetchall()
    conn.close()
    
    # Parse json metrics
    parsed_models = []
    for m in models:
        md = dict(m)
        try:
            md['metrics'] = json.loads(md['metrics'])
        except:
            md['metrics'] = {}
        parsed_models.append(md)
        
    return render_template('deployment.html', models=parsed_models)

@app.route('/model/<int:model_id>/test_details', methods=['GET'])
def get_model_test_details(model_id):
    conn = get_db_connection()
    model = conn.execute('SELECT * FROM models WHERE id = ?', (model_id,)).fetchone()
    if not model:
        conn.close()
        return jsonify({'error': 'Model not found'}), 404
        
    dataset = conn.execute('SELECT * FROM datasets WHERE id = ?', (model['dataset_id'],)).fetchone()
    conn.close()
    
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], dataset['filename'])
    try:
        df = load_dataset(filepath)
        if model['target_column'] in df.columns:
            df = df.drop(columns=[model['target_column']])
            
        features_info = []
        for col in df.columns:
            dtype = str(df[col].dtype)
            if 'object' in dtype or 'category' in dtype or df[col].nunique() < 10: # treat small nunique as categorical too
                unique_vals = df[col].astype(str).dropna().unique().tolist()
                features_info.append({
                    'name': col,
                    'type': 'categorical',
                    'values': unique_vals
                })
            else:
                features_info.append({
                    'name': col,
                    'type': 'numeric',
                    'min': float(df[col].min()),
                    'max': float(df[col].max())
                })
                
        return jsonify({'success': True, 'features': features_info, 'problem_type': model['problem_type']})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/predict/<int:model_id>', methods=['POST'])
def predict_api(model_id):
    conn = get_db_connection()
    model_record = conn.execute('SELECT * FROM models WHERE id = ?', (model_id,)).fetchone()
    conn.close()
    
    if not model_record:
        return jsonify({'error': 'Model not found'}), 404
        
    try:
        model_path = os.path.join('models', model_record['model_filename'])
        model = joblib.load(model_path)
        
        data = request.json
        if not data or 'features' not in data:
            return jsonify({'error': 'Invalid JSON: please pass a "features" array of dictionaries.'}), 400
            
        df_input = pd.DataFrame(data['features'])
        
        # Simple One-Hot Encoding for categorical
        df_input = pd.get_dummies(df_input, drop_first=True)
        
        # Align columns with what the model expects
        if hasattr(model, 'feature_names_in_'):
            expected_cols = list(model.feature_names_in_)
            for col in expected_cols:
                if col not in df_input.columns:
                    df_input[col] = 0
            # Remove extra columns that model hasn't seen
            df_input = df_input[[col for col in df_input.columns if col in expected_cols]]
            # Reorder
            df_input = df_input[expected_cols]
        
        predictions = model.predict(df_input)
        
        return jsonify({
            'success': True,
            'predictions': predictions.tolist()
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/models/<path:filename>')
def download_model(filename):
    return send_from_directory('models', filename, as_attachment=True)

@app.route('/automl')
def automl_index():
    conn = get_db_connection()
    datasets = conn.execute('SELECT * FROM datasets ORDER BY uploaded_at DESC').fetchall()
    conn.close()
    return render_template('automl_index.html', datasets=datasets)

@app.route('/processing')
def processing_index():
    conn = get_db_connection()
    datasets = conn.execute('SELECT * FROM datasets ORDER BY uploaded_at DESC').fetchall()
    conn.close()
    return render_template('processing_index.html', datasets=datasets)

if __name__ == '__main__':
    app.run(debug=True, port=5000)
