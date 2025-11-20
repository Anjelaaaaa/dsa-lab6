from flask import Flask, jsonify
import sys

app = Flask(__name__)
port = int(sys.argv[1]) if len(sys.argv) > 1 else 5000

@app.route('/health')
def health():
    return jsonify({
        'status': 'работает',
        'instance_id': f'инстанс_{port}',
        'port': port
    })

@app.route('/process')
def process():
    return jsonify({
        'message': 'Запрос успешно обработан',
        'instance_id': f'инстанс_{port}',
        'port': port
    })

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=port)