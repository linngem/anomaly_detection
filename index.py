from flask import Flask, render_template, request, jsonify
import pandas as pd
import json
from sklearn.ensemble import IsolationForest
from flask_cors import CORS

app = Flask(__name__, static_folder='static')
CORS(app)


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/get_columns', methods=['POST'])
def get_columns():
    if 'file' not in request.files:
        return jsonify({"error": "No file provided"}), 400

    file = request.files['file']

    if not file.filename.endswith('.csv'):
        return jsonify({"error": "Invalid file format. Please upload a CSV file."}), 400

    try:
        df = pd.read_csv(file)
        df.columns = df.columns.str.strip().str.lower()
        numeric_cols = df.select_dtypes(include='number').columns.tolist()
        all_cols = df.columns.tolist()
        return jsonify({"columns": all_cols, "numeric_columns": numeric_cols})
    except Exception as e:
        return jsonify({"error": f"An error occurred: {str(e)}"}), 500


@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({"error": "No file provided"}), 400

    file = request.files['file']

    if not file.filename.endswith('.csv'):
        return jsonify({"error": "Invalid file format. Please upload a CSV file."}), 400

    try:
        df = pd.read_csv(file)

        columns = request.form.get('columns')
        contamination = float(request.form.get('contamination', 0.05))
        id_column = request.form.get('id_column', '')

        if columns:
            columns = json.loads(columns)

        df.columns = df.columns.str.strip().str.lower()
        id_column = id_column.strip().lower()

        invalid_columns = [col for col in columns if col not in df.columns]
        if invalid_columns:
            return jsonify({"error": f"Invalid columns: {', '.join(invalid_columns)}"}), 400

        selected_data = df[columns].apply(pd.to_numeric, errors='coerce').dropna()

        if selected_data.empty:
            return jsonify({"error": "The selected columns contain no valid numeric data."}), 400

        model = IsolationForest(contamination=contamination, random_state=42)
        predictions = model.fit_predict(selected_data)
        scores = model.decision_function(selected_data)

        df = df.loc[selected_data.index].copy()
        df['_anomaly'] = predictions          # -1 = anomaly, 1 = normal
        df['_score'] = scores                 # lower = more anomalous

        anomaly_count = int((df['_anomaly'] == -1).sum())
        total = len(df)
        anomaly_pct = round((anomaly_count / total) * 100, 2)

        records = df.to_dict(orient='records')

        stats = {}
        for col in columns:
            col_data = df[col]
            stats[col] = {
                "min": round(float(col_data.min()), 4),
                "max": round(float(col_data.max()), 4),
                "mean": round(float(col_data.mean()), 4),
                "std": round(float(col_data.std()), 4),
            }

        return jsonify({
            "records": records,
            "columns": columns,
            "id_column": id_column,
            "anomaly_count": anomaly_count,
            "total": total,
            "anomaly_percentage": anomaly_pct,
            "stats": stats,
        })

    except Exception as e:
        return jsonify({"error": f"An error occurred: {str(e)}"}), 500


if __name__ == '__main__':
    app.debug = True
    app.run(host='0.0.0.0', port=5000)
