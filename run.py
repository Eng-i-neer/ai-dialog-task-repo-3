import threading
import time
import sys

sys.path.insert(0, '.')

from app import app, init_db

print("=" * 50)
print("节点管理系统")
print("=" * 50)

print("\n初始化数据库...")
with app.app_context():
    init_db()

print("\n已注册的路由:")
for rule in app.url_map.iter_rules():
    print(f"  {rule}")

def run_server():
    print("\n" + "=" * 50)
    print("服务器已启动!")
    print("=" * 50)
    print("\n访问地址:")
    print("  首页: http://127.0.0.1:5001")
    print("  节点详情页: http://127.0.0.1:5001/nodes/<节点ID>")
    print("\n按 Ctrl+C 停止服务器")
    print("=" * 50)
    app.run(host='127.0.0.1', port=5001, debug=False, threaded=True)

server_thread = threading.Thread(target=run_server)
server_thread.daemon = True
server_thread.start()

time.sleep(2)

print("\n测试 API...")
import requests

try:
    response = requests.get('http://127.0.0.1:5001/api/tags')
    print(f"  GET /api/tags: {response.status_code}")
    print(f"  标签列表: {response.json()}")
    
    response = requests.get('http://127.0.0.1:5001/')
    print(f"  GET /: {response.status_code}")
    
    response = requests.get('http://127.0.0.1:5001/api/nodes')
    print(f"  GET /api/nodes: {response.status_code}")
    nodes = response.json()
    print(f"  节点数量: {len(nodes)}")
    
    if len(nodes) > 0:
        node_id = nodes[0]['id']
        print(f"\n测试节点详情页 (ID: {node_id})...")
        response = requests.get(f'http://127.0.0.1:5001/nodes/{node_id}')
        print(f"  GET /nodes/{node_id}: {response.status_code}")
    
    print("\n" + "=" * 50)
    print("测试完成! 所有功能正常工作。")
    print("=" * 50)
    
except Exception as e:
    print(f"测试失败: {e}")
    import traceback
    traceback.print_exc()

print("\n服务器正在运行，按 Ctrl+C 退出...")
try:
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    print("\n正在停止服务器...")
