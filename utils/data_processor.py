import pandas as pd
from sklearn.preprocessing import StandardScaler, MinMaxScaler, LabelEncoder
import numpy as np

def load_dataset(filepath):
    if filepath.endswith('.csv'):
        return pd.read_csv(filepath)
    else:
        return pd.read_excel(filepath)

def get_basic_stats(df):
    stats = df.describe().round(2).to_dict()
    missing = df.isnull().sum().to_dict()
    return {'stats': stats, 'missing': missing}

def get_correlation_matrix(df):
    numeric_df = df.select_dtypes(include=['number'])
    if numeric_df.empty:
        return {}
    corr = numeric_df.corr().round(2).fillna(0).to_dict()
    return corr

def apply_transformations(df, transformations):
    # transformations is a list of dicts: e.g. [{'column': 'Age', 'action': 'fillna_mean'}]
    df_transformed = df.copy()
    
    for t in transformations:
        col = t.get('column')
        action = t.get('action')
        
        if col not in df_transformed.columns:
            continue
            
        if action == 'drop_na':
            df_transformed.dropna(subset=[col], inplace=True)
        elif action == 'fillna_mean':
            if pd.api.types.is_numeric_dtype(df_transformed[col]):
                df_transformed[col] = df_transformed[col].fillna(df_transformed[col].mean())
        elif action == 'fillna_median':
            if pd.api.types.is_numeric_dtype(df_transformed[col]):
                df_transformed[col] = df_transformed[col].fillna(df_transformed[col].median())
        elif action == 'fillna_mode':
            if not df_transformed[col].mode().empty:
                df_transformed[col] = df_transformed[col].fillna(df_transformed[col].mode()[0])
        elif action == 'label_encode':
            le = LabelEncoder()
            # Replace NaNs safely before encoding
            df_transformed[col] = df_transformed[col].fillna('Unknown').astype(str)
            df_transformed[col] = le.fit_transform(df_transformed[col])
        elif action == 'standard_scale':
            if pd.api.types.is_numeric_dtype(df_transformed[col]):
                scaler = StandardScaler()
                df_transformed[col] = scaler.fit_transform(df_transformed[[col]])
        elif action == 'minmax_scale':
            if pd.api.types.is_numeric_dtype(df_transformed[col]):
                scaler = MinMaxScaler()
                df_transformed[col] = scaler.fit_transform(df_transformed[[col]])
                
    return df_transformed
