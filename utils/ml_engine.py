import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LogisticRegression, LinearRegression, Ridge
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor
from sklearn.svm import SVC, SVR
from sklearn.neighbors import KNeighborsClassifier, KNeighborsRegressor
import optuna
import joblib

def get_models(problem_type):
    if problem_type == 'classification':
        return {
            'Logistic Regression': LogisticRegression(max_iter=1000),
            'Random Forest': RandomForestClassifier(random_state=42),
            'Decision Tree': DecisionTreeClassifier(random_state=42),
            'SVM': SVC(probability=True, random_state=42),
            'KNN': KNeighborsClassifier()
        }
    else:
        return {
            'Linear/Ridge Regression': Ridge(random_state=42),
            'Random Forest': RandomForestRegressor(random_state=42),
            'Decision Tree': DecisionTreeRegressor(random_state=42),
            'SVM': SVR(),
            'KNN': KNeighborsRegressor()
        }

def evaluate_classification(y_true, y_pred):
    num_classes = len(np.unique(y_true))
    average_type = 'binary' if num_classes == 2 else 'weighted'
    
    return {
        'accuracy': round(accuracy_score(y_true, y_pred), 4),
        'precision': round(precision_score(y_true, y_pred, average=average_type, zero_division=0), 4),
        'recall': round(recall_score(y_true, y_pred, average=average_type, zero_division=0), 4),
        'f1': round(f1_score(y_true, y_pred, average=average_type, zero_division=0), 4)
    }

def evaluate_regression(y_true, y_pred):
    return {
        'rmse': round(np.sqrt(mean_squared_error(y_true, y_pred)), 4),
        'mae': round(mean_absolute_error(y_true, y_pred), 4),
        'r2': round(r2_score(y_true, y_pred), 4)
    }

def train_optuna(X_train, y_train, problem_type, model_name):
    def objective(trial):
        if model_name == 'Random Forest':
            n_estimators = trial.suggest_int('n_estimators', 50, 150)
            max_depth = trial.suggest_int('max_depth', 3, 10)
            model = RandomForestClassifier(n_estimators=n_estimators, max_depth=max_depth, random_state=42) if problem_type == 'classification' else RandomForestRegressor(n_estimators=n_estimators, max_depth=max_depth, random_state=42)
        elif model_name == 'Decision Tree':
            max_depth = trial.suggest_int('max_depth', 3, 15)
            model = DecisionTreeClassifier(max_depth=max_depth, random_state=42) if problem_type == 'classification' else DecisionTreeRegressor(max_depth=max_depth, random_state=42)
        elif model_name == 'KNN':
            n_neighbors = trial.suggest_int('n_neighbors', 3, 11)
            model = KNeighborsClassifier(n_neighbors=n_neighbors) if problem_type == 'classification' else KNeighborsRegressor(n_neighbors=n_neighbors)
        else:
            model = RandomForestClassifier(random_state=42) if problem_type == 'classification' else RandomForestRegressor(random_state=42)
                
        scoring = 'accuracy' if problem_type == 'classification' else 'r2'
        scores = cross_val_score(model, X_train, y_train, cv=3, scoring=scoring)
        return scores.mean()

    study = optuna.create_study(direction="maximize")
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    study.optimize(objective, n_trials=5) # extremely small for quick response
    
    return study.best_params

def get_tuned_model(model_name, problem_type, best_params):
    if model_name == 'Random Forest':
        return RandomForestClassifier(**best_params, random_state=42) if problem_type == 'classification' else RandomForestRegressor(**best_params, random_state=42)
    elif model_name == 'Decision Tree':
        return DecisionTreeClassifier(**best_params, random_state=42) if problem_type == 'classification' else DecisionTreeRegressor(**best_params, random_state=42)
    elif model_name == 'KNN':
        return KNeighborsClassifier(**best_params) if problem_type == 'classification' else KNeighborsRegressor(**best_params)
    return get_models(problem_type)[model_name] 

def run_automl(df, target_col, features, problem_type, models_to_train, use_optuna=False):
    # drop missing targets
    df = df.dropna(subset=[target_col] + features)
    
    X = df[features]
    y = df[target_col]
    
    X = pd.get_dummies(X, drop_first=True)
    
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
    models = get_models(problem_type)
    
    results = {}
    best_model = None
    best_score = -float('inf') if problem_type == 'classification' else float('inf')
    best_model_name = ""
    
    for model_name in models_to_train:
        if model_name not in models: continue
        
        try:
            model = models[model_name]
            
            if use_optuna and model_name in ['Random Forest', 'Decision Tree', 'KNN']:
                best_params = train_optuna(X_train, y_train, problem_type, model_name)
                model = get_tuned_model(model_name, problem_type, best_params)
            
            model.fit(X_train, y_train)
            preds = model.predict(X_test)
            
            if problem_type == 'classification':
                metrics = evaluate_classification(y_test, preds)
                if metrics['accuracy'] > best_score:
                    best_score = metrics['accuracy']
                    best_model = model
                    best_model_name = model_name
            else:
                metrics = evaluate_regression(y_test, preds)
                if metrics['rmse'] < best_score:
                    best_score = metrics['rmse']
                    best_model = model
                    best_model_name = model_name
                    
            results[model_name] = metrics
        except Exception as e:
            results[model_name] = {'error': str(e)}
            
    return {
        'results': results,
        'best_model_name': best_model_name,
        'best_model_obj': best_model,
        'feature_names': list(X.columns)
    }
