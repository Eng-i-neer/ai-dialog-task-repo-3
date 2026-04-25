import sys
sys.path.insert(0, '.')

from app import app, init_db

print("=" * 50)
print("节点管理系统 - 端口 5002")
print("=" * 50)

print("\n初始化数据库...")
with app.app_context():
    init_db()

print("\n已注册的路由:")
for rule in app.url_map.iter_rules():
    print(f"  {rule}")

print("\n" + "=" * 50)
print("服务器已启动!")
print("=" * 50)
print("\n访问地址:")
print("  首页: http://127.0.0.1:5002")
print("  节点详情页: http://127.0.0.1:5002/nodes/<节点ID>")
print("\n按 Ctrl+C 停止服务器")
print("=" * 50)

app.run(host='127.0.0.1', port=5002, debug=False, threaded=True)
