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
        
        # Стартовые инстансы
        default_instances = [
            {'ip': '127.0.0.1', 'port': 5001, 'active': True},
            {'ip': '127.0.0.1', 'port': 5002, 'active': True},
            {'ip': '127.0.0.1', 'port': 5003, 'active': True}
        ]
        
        for instance in default_instances:
            self.instances.append(instance)
        
        self.start_health_check()
    
    def start_health_check(self):
        def health_check_worker():
            while True:
                self.check_instances_health()
                time.sleep(self.health_check_interval)
        
        thread = threading.Thread(target=health_check_worker, daemon=True)
        thread.start()
    
    def check_instances_health(self):
        for instance in list(self.instances):
            try:
                url = f"http://{instance['ip']}:{instance['port']}/health"
                response = requests.get(url, timeout=2)
                instance['active'] = response.status_code == 200
            except:
                instance['active'] = False
    
    def get_next_instance(self):
        """Реализация Round Robin стратегии"""
        if not self.instances:
            return None
        
        # Получаем только активные инстансы
        active_instances = [inst for inst in self.instances if inst['active']]
        if not active_instances:
            return None
        
        # Round Robin: выбираем следующий инстанс по кругу
        instance = active_instances[self.current_index % len(active_instances)]
        self.current_index = (self.current_index + 1) % len(active_instances)
        return instance
    
    def add_instance(self, ip, port):
        for instance in self.instances:
            if instance['ip'] == ip and instance['port'] == port:
                return False, "Инстанс уже существует"
        
        new_instance = {'ip': ip, 'port': port, 'active': True}
        self.instances.append(new_instance)
        return True, "Инстанс успешно добавлен"
    
    def remove_instance(self, index):
        try:
            if 0 <= index < len(self.instances):
                # Сохраняем текущий индекс для корректного Round Robin после удаления
                current_instance = list(self.instances)[self.current_index % len(self.instances)]
                
                new_instances = deque()
                for i, instance in enumerate(self.instances):
                    if i != index:
                        new_instances.append(instance)
                
                self.instances = new_instances
                
                # Обновляем current_index чтобы Round Robin продолжал работать корректно
                if self.instances:
                    try:
                        self.current_index = list(self.instances).index(current_instance) % len(self.instances)
                    except ValueError:
                        self.current_index = 0
                
                return True, "Инстанс успешно удален"
            return False, "Неверный индекс"
        except Exception as e:
            return False, f"Ошибка: {str(e)}"
    
    def get_instances_info(self):
        return [{
            'ip': instance['ip'],
            'port': instance['port'],
            'active': instance['active']
        } for instance in self.instances]

load_balancer = LoadBalancer()


@app.route('/')
def index():
    instances_info = load_balancer.get_instances_info()
    active_count = sum(1 for inst in instances_info if inst['active'])
    return render_template('index.html', 
                         instances=instances_info,
                         total_instances=len(instances_info),
                         active_instances=active_count)


@app.route('/health')
def health():
    """Проверяет состояние всех инстансов"""
    instances_info = load_balancer.get_instances_info()
    active_count = sum(1 for inst in instances_info if inst['active'])
    
    return jsonify({
        'status': 'балансировщик_работает',
        'instances': instances_info,
        'total_instances': len(instances_info),
        'active_instances': active_count
    })


@app.route('/process')
def process():
    """Перенаправляет запросы на активный инстанс используя Round Robin"""
    instance = load_balancer.get_next_instance()
    
    if not instance:
        return jsonify({'error': 'Нет доступных инстансов'}), 503
    
    try:
        url = f"http://{instance['ip']}:{instance['port']}/process"
        response = requests.get(url, timeout=5)
        return jsonify(response.json())
    except:
        return jsonify({'error': f'Инстанс {instance["ip"]}:{instance["port"]} недоступен'}), 502


@app.route('/add_instance', methods=['POST'])
def add_instance():
    """Добавляет новый инстанс в пул"""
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
    """Удаляет инстанс из пула по индексу"""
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
    """Перехватывает все запросы и перенаправляет их используя Round Robin"""
    instance = load_balancer.get_next_instance()
    
    if not instance:
        return jsonify({'error': 'Нет доступных инстансов'}), 503
    
    try:
        url = f"http://{instance['ip']}:{instance['port']}/{path}"
        response = requests.get(url, timeout=5)
        return jsonify(response.json()), response.status_code
    except:
        return jsonify({'error': f'Инстанс {instance["ip"]}:{instance["port"]} недоступен'}), 502


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000, debug=True)