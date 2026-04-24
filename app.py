from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, jsonify
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import relationship

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///nodes.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

node_tags = db.Table(
    'node_tags',
    db.Column('node_id', db.Integer, db.ForeignKey('node.id'), primary_key=True),
    db.Column('tag_id', db.Integer, db.ForeignKey('tag.id'), primary_key=True)
)

node_relations = db.Table(
    'node_relations',
    db.Column('from_node_id', db.Integer, db.ForeignKey('node.id'), primary_key=True),
    db.Column('to_node_id', db.Integer, db.ForeignKey('node.id'), primary_key=True)
)

class Tag(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    color = db.Column(db.String(7), default='#6c757d')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Node(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, default='')
    node_type = db.Column(db.String(20), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    is_completed = db.Column(db.Boolean, default=False)
    due_date = db.Column(db.DateTime, nullable=True)
    
    tags = relationship('Tag', secondary=node_tags, backref='nodes')
    related_to = relationship(
        'Node', 
        secondary=node_relations,
        primaryjoin='Node.id == node_relations.c.from_node_id',
        secondaryjoin='Node.id == node_relations.c.to_node_id',
        backref='related_from'
    )

def init_db():
    with app.app_context():
        db.create_all()
        if Tag.query.count() == 0:
            default_tags = [
                Tag(name='工作', color='#007bff'),
                Tag(name='个人', color='#28a745'),
                Tag(name='重要', color='#dc3545'),
                Tag(name='学习', color='#17a2b8')
            ]
            for tag in default_tags:
                db.session.add(tag)
            db.session.commit()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/nodes', methods=['GET'])
def get_nodes():
    node_type = request.args.get('type')
    tag_name = request.args.get('tag')
    search_query = request.args.get('search')
    
    query = Node.query
    
    if node_type:
        query = query.filter(Node.node_type == node_type)
    
    if tag_name:
        query = query.join(Node.tags).filter(Tag.name == tag_name)
    
    if search_query:
        query = query.filter(
            db.or_(
                Node.title.contains(search_query),
                Node.content.contains(search_query)
            )
        )
    
    query = query.order_by(Node.updated_at.desc())
    nodes = query.all()
    
    result = []
    for node in nodes:
        node_data = {
            'id': node.id,
            'title': node.title,
            'content': node.content,
            'node_type': node.node_type,
            'created_at': node.created_at.isoformat(),
            'updated_at': node.updated_at.isoformat(),
            'is_completed': node.is_completed,
            'due_date': node.due_date.isoformat() if node.due_date else None,
            'tags': [{'id': t.id, 'name': t.name, 'color': t.color} for t in node.tags],
            'related_to': [{'id': r.id, 'title': r.title} for r in node.related_to]
        }
        result.append(node_data)
    
    return jsonify(result)

@app.route('/api/nodes/<int:node_id>', methods=['GET'])
def get_node(node_id):
    node = Node.query.get_or_404(node_id)
    
    node_data = {
        'id': node.id,
        'title': node.title,
        'content': node.content,
        'node_type': node.node_type,
        'created_at': node.created_at.isoformat(),
        'updated_at': node.updated_at.isoformat(),
        'is_completed': node.is_completed,
        'due_date': node.due_date.isoformat() if node.due_date else None,
        'tags': [{'id': t.id, 'name': t.name, 'color': t.color} for t in node.tags],
        'related_to': [{'id': r.id, 'title': r.title} for r in node.related_to]
    }
    
    return jsonify(node_data)

@app.route('/api/nodes', methods=['POST'])
def create_node():
    data = request.get_json()
    
    if not data or 'title' not in data:
        return jsonify({'error': 'Title is required'}), 400
    
    node_type = data.get('node_type', 'note')
    
    # OKR默认模板内容
    default_okr_content = '''### Objective（目标）
请输入你的目标描述

### Key Results（关键结果）
1. [ ] 关键结果 1（例如：完成项目文档的80%）
2. [ ] 关键结果 2（例如：代码覆盖率达到90%）
3. [ ] 关键结果 3（例如：用户满意度提升10%）
'''
    
    node = Node(
        title=data['title'],
        content=data.get('content', default_okr_content if node_type == 'okr' else ''),
        node_type=node_type
    )
    
    if node.node_type == 'task':
        node.is_completed = data.get('is_completed', False)
        due_date_str = data.get('due_date')
        if due_date_str:
            try:
                node.due_date = datetime.fromisoformat(due_date_str)
            except ValueError:
                pass
    
    tag_ids = data.get('tag_ids', [])
    for tag_id in tag_ids:
        tag = Tag.query.get(tag_id)
        if tag:
            node.tags.append(tag)
    
    related_ids = data.get('related_ids', [])
    for rel_id in related_ids:
        rel_node = Node.query.get(rel_id)
        if rel_node and rel_node.id != node.id:
            node.related_to.append(rel_node)
    
    db.session.add(node)
    db.session.commit()
    
    return jsonify({'id': node.id, 'message': 'Node created successfully'}), 201

@app.route('/api/nodes/<int:node_id>', methods=['PUT'])
def update_node(node_id):
    node = Node.query.get_or_404(node_id)
    data = request.get_json()
    
    if 'title' in data:
        node.title = data['title']
    if 'content' in data:
        node.content = data['content']
    
    if node.node_type == 'task':
        if 'is_completed' in data:
            node.is_completed = data['is_completed']
        if 'due_date' in data:
            due_date_str = data['due_date']
            if due_date_str:
                try:
                    node.due_date = datetime.fromisoformat(due_date_str)
                except ValueError:
                    pass
            else:
                node.due_date = None
    
    if 'tag_ids' in data:
        node.tags = []
        for tag_id in data['tag_ids']:
            tag = Tag.query.get(tag_id)
            if tag:
                node.tags.append(tag)
    
    if 'related_ids' in data:
        node.related_to = []
        for rel_id in data['related_ids']:
            rel_node = Node.query.get(rel_id)
            if rel_node and rel_node.id != node.id:
                node.related_to.append(rel_node)
    
    db.session.commit()
    
    return jsonify({'message': 'Node updated successfully'})

@app.route('/api/nodes/<int:node_id>', methods=['DELETE'])
def delete_node(node_id):
    node = Node.query.get_or_404(node_id)
    
    db.session.delete(node)
    db.session.commit()
    
    return jsonify({'message': 'Node deleted successfully'})

@app.route('/api/tags', methods=['GET'])
def get_tags():
    tags = Tag.query.all()
    result = [
        {'id': t.id, 'name': t.name, 'color': t.color} for t in tags
    ]
    return jsonify(result)

@app.route('/api/tags', methods=['POST'])
def create_tag():
    data = request.get_json()
    
    if not data or 'name' not in data:
        return jsonify({'error': 'Tag name is required'}), 400
    
    existing_tag = Tag.query.filter_by(name=data['name']).first()
    if existing_tag:
        return jsonify({'error': 'Tag already exists'}), 400
    
    tag = Tag(
        name=data['name'],
        color=data.get('color', '#6c757d')
    )
    
    db.session.add(tag)
    db.session.commit()
    
    return jsonify({'id': tag.id, 'message': 'Tag created successfully'}), 201

@app.route('/api/nodes/<int:node_id>/toggle', methods=['POST'])
def toggle_task(node_id):
    node = Node.query.get_or_404(node_id)
    
    if node.node_type != 'task':
        return jsonify({'error': 'Only tasks can be toggled'}), 400
    
    node.is_completed = not node.is_completed
    db.session.commit()
    
    return jsonify({'is_completed': node.is_completed})

@app.route('/nodes/<int:node_id>')
def node_detail(node_id):
    node = Node.query.get_or_404(node_id)
    
    all_tags = Tag.query.all()
    all_nodes = Node.query.filter(Node.id != node_id).all()
    
    node_data = {
        'id': node.id,
        'title': node.title,
        'content': node.content,
        'node_type': node.node_type,
        'created_at': node.created_at.isoformat(),
        'updated_at': node.updated_at.isoformat(),
        'is_completed': node.is_completed,
        'due_date': node.due_date.isoformat() if node.due_date else None,
        'tags': [{'id': t.id, 'name': t.name, 'color': t.color} for t in node.tags],
        'related_to': [{'id': r.id, 'title': r.title} for r in node.related_to]
    }
    
    tags_json = [{'id': t.id, 'name': t.name, 'color': t.color} for t in all_tags]
    nodes_json = [{'id': n.id, 'title': n.title} for n in all_nodes]
    
    return render_template(
        'node_detail.html',
        node=node_data,
        all_tags=tags_json,
        all_nodes=nodes_json
    )

if __name__ == '__main__':
    init_db()
    app.run(debug=False, port=5000)
