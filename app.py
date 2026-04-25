from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, jsonify
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import relationship
import json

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
    
    progress = db.Column(db.Float, default=0.0)
    metadata_json = db.Column(db.Text, default='{}')
    
    tags = relationship('Tag', secondary=node_tags, backref='nodes')
    related_to = relationship(
        'Node', 
        secondary=node_relations,
        primaryjoin='Node.id == node_relations.c.from_node_id',
        secondaryjoin='Node.id == node_relations.c.to_node_id',
        backref='related_from'
    )
    
    @property
    def node_metadata(self):
        try:
            return json.loads(self.metadata_json or '{}')
        except:
            return {}
    
    @node_metadata.setter
    def node_metadata(self, value):
        self.metadata_json = json.dumps(value, ensure_ascii=False)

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

def calculate_kr_progress(kr_data, all_nodes):
    task_ids = kr_data.get('tasks', [])
    if not task_ids:
        return 1.0 if kr_data.get('is_completed', False) else 0.0
    
    completed_count = 0
    for task_id in task_ids:
        for node in all_nodes:
            if node.id == task_id and node.node_type == 'task':
                if node.is_completed:
                    completed_count += 1
                break
    
    return completed_count / len(task_ids) if task_ids else 0.0

def calculate_okr_overall_progress(okr_node):
    if okr_node.node_type != 'okr':
        return 0.0
    
    metadata = okr_node.node_metadata
    key_results = metadata.get('key_results', [])
    if not key_results:
        return 1.0 if okr_node.is_completed else 0.0
    
    all_nodes = Node.query.all()
    
    total_weight = 0.0
    weighted_progress = 0.0
    
    for kr in key_results:
        weight = kr.get('weight', 0.0)
        total_weight += weight
        
        kr_progress = kr.get('progress', 0.0)
        if not kr.get('tasks'):
            kr_progress = 1.0 if kr.get('is_completed', False) else 0.0
        
        weighted_progress += kr_progress * weight
    
    if total_weight == 0:
        return 0.0
    
    return weighted_progress / total_weight

@app.route('/api/nodes/<int:node_id>/metadata', methods=['GET', 'PUT'])
def get_node_metadata(node_id):
    node = Node.query.get_or_404(node_id)
    
    if request.method == 'GET':
        return jsonify({
            'metadata': node.node_metadata,
            'progress': node.progress
        })
    
    if request.method == 'PUT':
        data = request.get_json()
        
        if 'metadata' in data:
            node.node_metadata = data['metadata']
        
        if 'progress' in data:
            node.progress = data['progress']
        
        db.session.commit()
        
        return jsonify({'message': 'Metadata updated successfully'})

@app.route('/api/nodes/<int:okr_id>/key_results', methods=['GET', 'PUT'])
def okr_key_results(okr_id):
    okr_node = Node.query.get_or_404(okr_id)
    
    if okr_node.node_type != 'okr':
        return jsonify({'error': 'Node is not an OKR'}), 400
    
    if request.method == 'GET':
        metadata = okr_node.node_metadata
        key_results = metadata.get('key_results', [])
        
        all_nodes = Node.query.all()
        task_nodes = {}
        for node in all_nodes:
            if node.node_type == 'task':
                task_nodes[node.id] = {
                    'id': node.id,
                    'title': node.title,
                    'is_completed': node.is_completed
                }
        
        result = []
        for kr in key_results:
            kr_result = dict(kr)
            kr_progress = kr.get('progress', 0.0)
            
            task_ids = kr.get('tasks', [])
            if task_ids:
                completed_count = 0
                for task_id in task_ids:
                    if task_id in task_nodes and task_nodes[task_id]['is_completed']:
                        completed_count += 1
                kr_progress = completed_count / len(task_ids) if task_ids else 0.0
            elif kr.get('is_completed', False):
                kr_progress = 1.0
            
            kr_result['calculated_progress'] = kr_progress
            kr_result['task_details'] = [task_nodes.get(tid, {'id': tid, 'title': 'Unknown', 'is_completed': False}) for tid in task_ids]
            result.append(kr_result)
        
        return jsonify({
            'key_results': result,
            'overall_progress': calculate_okr_overall_progress(okr_node)
        })
    
    if request.method == 'PUT':
        data = request.get_json()
        
        metadata = okr_node.node_metadata
        metadata['key_results'] = data.get('key_results', [])
        okr_node.node_metadata = metadata
        
        okr_node.progress = calculate_okr_overall_progress(okr_node)
        
        db.session.commit()
        
        return jsonify({'message': 'Key Results updated successfully'})

@app.route('/api/nodes/<int:task_id>/update_progress', methods=['POST'])
def update_task_progress(task_id):
    task_node = Node.query.get_or_404(task_id)
    
    if task_node.node_type != 'task':
        return jsonify({'error': 'Node is not a Task'}), 400
    
    data = request.get_json()
    if 'is_completed' in data:
        task_node.is_completed = data['is_completed']
        db.session.commit()
    
    all_okrs = Node.query.filter_by(node_type='okr').all()
    affected_okrs = []
    
    for okr in all_okrs:
        metadata = okr.metadata
        key_results = metadata.get('key_results', [])
        updated = False
        
        for kr in key_results:
            task_ids = kr.get('tasks', [])
            if task_id in task_ids:
                kr['progress'] = calculate_kr_progress(kr, Node.query.all())
                updated = True
        
        if updated:
            okr.metadata = metadata
            okr.progress = calculate_okr_overall_progress(okr)
            affected_okrs.append(okr.id)
    
    db.session.commit()
    
    return jsonify({
        'message': 'Task progress updated',
        'affected_okrs': affected_okrs
    })

@app.route('/dashboard')
def dashboard():
    return render_template('dashboard.html')

@app.route('/api/dashboard/stats')
def dashboard_stats():
    all_nodes = Node.query.all()
    
    stats = {
        'total_nodes': len(all_nodes),
        'by_type': {
            'note': 0,
            'task': 0,
            'okr': 0
        },
        'tasks': {
            'total': 0,
            'completed': 0,
            'pending': 0
        },
        'okrs': {
            'total': 0,
            'avg_progress': 0.0
        }
    }
    
    total_okr_progress = 0.0
    okr_count = 0
    
    for node in all_nodes:
        if node.node_type in stats['by_type']:
            stats['by_type'][node.node_type] += 1
        
        if node.node_type == 'task':
            stats['tasks']['total'] += 1
            if node.is_completed:
                stats['tasks']['completed'] += 1
            else:
                stats['tasks']['pending'] += 1
        
        if node.node_type == 'okr':
            stats['okrs']['total'] += 1
            okr_progress = calculate_okr_overall_progress(node)
            total_okr_progress += okr_progress
            okr_count += 1
    
    if okr_count > 0:
        stats['okrs']['avg_progress'] = total_okr_progress / okr_count
    
    if stats['tasks']['total'] > 0:
        stats['tasks']['completion_rate'] = stats['tasks']['completed'] / stats['tasks']['total']
    else:
        stats['tasks']['completion_rate'] = 0.0
    
    return jsonify(stats)

@app.route('/api/dashboard/tag_stats')
def dashboard_tag_stats():
    all_tags = Tag.query.all()
    
    tag_stats = []
    for tag in all_tags:
        task_count = 0
        completed_count = 0
        
        for node in tag.nodes:
            if node.node_type == 'task':
                task_count += 1
                if node.is_completed:
                    completed_count += 1
        
        tag_stats.append({
            'id': tag.id,
            'name': tag.name,
            'color': tag.color,
            'task_count': task_count,
            'completed_count': completed_count,
            'completion_rate': completed_count / task_count if task_count > 0 else 0.0
        })
    
    return jsonify(tag_stats)

@app.route('/api/dashboard/recent_activities')
def dashboard_recent_activities():
    recent_nodes = Node.query.order_by(Node.updated_at.desc()).limit(10).all()
    
    activities = []
    for node in recent_nodes:
        activity_type = 'update'
        if node.created_at == node.updated_at:
            activity_type = 'create'
        
        activities.append({
            'id': node.id,
            'title': node.title,
            'type': node.node_type,
            'activity_type': activity_type,
            'updated_at': node.updated_at.isoformat(),
            'created_at': node.created_at.isoformat()
        })
    
    return jsonify(activities)
