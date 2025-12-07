from flask import Flask, request, jsonify, render_template
import requests
import threading
import time
from collections import deque

app = Flask(__name__)

class LoadBalancer:
    def __init__(self):
        self.instances = deque()
        self.current_index = 0
        self.health_check_interval = 5
        
        # Изначальные серверы для балансировки
        default_instances = [
            {'ip': '127.0.0.1', 'port': 5001, 'active': True},
            {'ip': '127.0.0.1', 'port': 5002, 'active': True},
            {'ip': '127.0.0.1', 'port': 5003, 'active': True}
        ]
        
        for instance in default_instances:
            self.instances.append(instance)
        
        self.start_health_check()  # Запускаем проверку здоровья
    
    def start_health_check(self):
        # Фоновый поток для проверки состояния серверов
        def health_check_worker():
            while True:
                self.check_instances_health()
                time.sleep(self.health_check_interval)
        
        thread = threading.Thread(target=health_check_worker, daemon=True)
        thread.start()
    
    def check_instances_health(self):
        # Проверяем доступность каждого сервера
        for instance in list(self.instances):
            try:
                url = f"http://{instance['ip']}:{instance['port']}/health"
                response = requests.get(url, timeout=2)
                instance['active'] = response.status_code == 200
            except:
                instance['active'] = False
    
    def get_next_instance(self):
        # Round Robin алгоритм - по очереди выбираем активные серверы
        if not self.instances:
            return None
        
        active_instances = [inst for inst in self.instances if inst['active']]
        if not active_instances:
            return None
        
        instance = active_instances[self.current_index % len(active_instances)]
        self.current_index = (self.current_index + 1) % len(active_instances)
        return instance
    
    def add_instance(self, ip, port):
        # Добавляем новый сервер в пул
        for instance in self.instances:
            if instance['ip'] == ip and instance['port'] == port:
                return False, "Сервер уже существует"
        
        new_instance = {'ip': ip, 'port': port, 'active': True}
        self.instances.append(new_instance)
        return True, "Сервер успешно добавлен"
    
    def remove_instance(self, index):
        # Удаляем сервер по индексу
        if 0 <= index < len(self.instances):
            instance_to_remove = list(self.instances)[index]
            self.instances.remove(instance_to_remove)
            
            if self.current_index >= len(self.instances):
                self.current_index = 0
            
            return True, "Сервер удален"
        return False, "Неверный индекс"
    
    def get_instances_info(self):
        # Получаем информацию о всех серверах
        return [{
            'ip': instance['ip'],
            'port': instance['port'],
            'active': instance['active']
        } for instance in self.instances]

# Создаем один экземпляр балансировщика
load_balancer = LoadBalancer()


@app.route('/')
def index():
    # Главная страница с информацией о серверах
    instances_info = load_balancer.get_instances_info()
    active_count = sum(1 for inst in instances_info if inst['active'])
    return render_template('index.html', 
                         instances=instances_info,
                         total_instances=len(instances_info),
                         active_instances=active_count)


@app.route('/health')
def health():
    # Проверка состояния балансировщика
    instances_info = load_balancer.get_instances_info()
    active_count = sum(1 for inst in instances_info if inst['active'])
    
    return jsonify({
        'status': 'работает',
        'instances': instances_info,
        'total_instances': len(instances_info),
        'active_instances': active_count
    })


@app.route('/process')
def process():
    # Обработка запроса с балансировкой нагрузки
    instance = load_balancer.get_next_instance()
    
    if not instance:
        return jsonify({'error': 'Нет доступных серверов'}), 503
    
    try:
        url = f"http://{instance['ip']}:{instance['port']}/process"
        response = requests.get(url, timeout=5)
        return jsonify(response.json())
    except:
        return jsonify({'error': f'Сервер {instance["ip"]}:{instance["port"]} недоступен'}), 502


@app.route('/add_instance', methods=['POST'])
def add_instance():
    # Добавление нового сервера
    ip = request.form.get('ip', '127.0.0.1')
    port = request.form.get('port', type=int)
    
    if not port:
        return jsonify({'error': 'Порт обязателен'}), 400
    
    success, message = load_balancer.add_instance(ip, port)
    
    if success:
        return jsonify({'message': message}), 201
    else:
        return jsonify({'error': message}), 400


@app.route('/remove_instance', methods=['POST'])
def remove_instance():
    # Удаление сервера
    index = request.form.get('index', type=int)
    
    if index is None:
        return jsonify({'error': 'Индекс обязателен'}), 400
    
    success, message = load_balancer.remove_instance(index)
    
    if success:
        return jsonify({'message': message}), 200
    else:
        return jsonify({'error': message}), 400


@app.route('/<path:path>', methods=['GET'])
def catch_all(path):
    # Перехват всех GET запросов для балансировки
    instance = load_balancer.get_next_instance()
    
    if not instance:
        return jsonify({'error': 'Нет доступных серверов'}), 503
    
    try:
        url = f"http://{instance['ip']}:{instance['port']}/{path}"
        response = requests.get(url, timeout=5)
        return jsonify(response.json()), response.status_code
    except:
        return jsonify({'error': f'Сервер {instance["ip"]}:{instance["port"]} недоступен'}), 502


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000, debug=True)