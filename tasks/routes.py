from flask import Blueprint, request, jsonify, g, render_template
from auth.decorators import token_required, admin_required
from db.dynamodb import (
    create_task, get_task, get_all_tasks, get_tasks_by_user,
    update_task, delete_task, get_user_by_id, get_all_employees, get_all_users
)
from notifications.sns_service import send_task_notification
import logging

logger = logging.getLogger(__name__)
tasks_bp = Blueprint('tasks', __name__)


# ─── PAGE ROUTES ────────────────────────────────────────────────────

@tasks_bp.route('/dashboard')
@token_required
def dashboard():
    """Render dashboard based on user role."""
    user = g.current_user
    if user['role'] == 'admin':
        return render_template('admin_dashboard.html', user=user)
    else:
        return render_template('employee_dashboard.html', user=user)


# ─── API ROUTES ─────────────────────────────────────────────────────

@tasks_bp.route('/api/tasks', methods=['POST'])
@token_required
@admin_required
def create_new_task():
    """
    Create a new task (Admin only).
    ---
    tags:
      - Tasks
    security:
      - Bearer: []
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required:
            - title
            - description
            - assignedTo
          properties:
            title:
              type: string
            description:
              type: string
            assignedTo:
              type: string
              description: userId of the employee
            priority:
              type: string
              enum: [low, medium, high, critical]
            dueDate:
              type: string
              format: date
    responses:
      201:
        description: Task created successfully
      400:
        description: Missing required fields
      403:
        description: Admin access required
    """
    data = request.get_json()
    if not data:
        return jsonify({'error': 'Request body is required'}), 400

    title = data.get('title', '').strip()
    description = data.get('description', '').strip()
    assigned_to = data.get('assignedTo', '').strip()
    priority = data.get('priority', 'medium').lower()
    due_date = data.get('dueDate', '')

    if not all([title, description, assigned_to]):
        return jsonify({'error': 'Title, description, and assignedTo are required'}), 400

    if priority not in ['low', 'medium', 'high', 'critical']:
        return jsonify({'error': 'Priority must be low, medium, high, or critical'}), 400

    # Verify the assigned employee exists
    employee = get_user_by_id(assigned_to)
    if not employee:
        return jsonify({'error': 'Assigned employee not found'}), 404

    try:
        task = create_task(
            title=title,
            description=description,
            assigned_to=assigned_to,
            assigned_by=g.current_user['userId'],
            priority=priority,
            due_date=due_date
        )

        # Send SNS notification
        send_task_notification(
            employee_email=employee.get('email', ''),
            employee_name=employee.get('name', ''),
            task_title=title,
            task_description=description,
            assigned_by_name=g.current_user.get('name', 'Manager')
        )

        return jsonify({
            'message': 'Task created successfully',
            'task': task
        }), 201

    except Exception as e:
        logger.error(f"Failed to create task: {str(e)}")
        return jsonify({'error': f'Failed to create task: {str(e)}'}), 500


@tasks_bp.route('/api/tasks', methods=['GET'])
@token_required
def list_tasks():
    """
    List tasks. Admin sees all, Employee sees only assigned tasks.
    ---
    tags:
      - Tasks
    security:
      - Bearer: []
    responses:
      200:
        description: List of tasks
    """
    user = g.current_user

    try:
        if user['role'] == 'admin':
            tasks = get_all_tasks()
        else:
            tasks = get_tasks_by_user(user['userId'])

        # Enrich with assignee info
        for task in tasks:
            assignee = get_user_by_id(task.get('assignedTo', ''))
            if assignee:
                task['assigneeName'] = assignee.get('name', 'Unknown')
                task['assigneeEmail'] = assignee.get('email', '')
            assigner = get_user_by_id(task.get('assignedBy', ''))
            if assigner:
                task['assignerName'] = assigner.get('name', 'Unknown')

        return jsonify({'tasks': tasks}), 200
    except Exception as e:
        logger.error(f"Failed to list tasks: {str(e)}")
        return jsonify({'error': f'Failed to list tasks: {str(e)}'}), 500


@tasks_bp.route('/api/tasks/<task_id>', methods=['GET'])
@token_required
def get_single_task(task_id):
    """
    Get a single task by ID.
    ---
    tags:
      - Tasks
    security:
      - Bearer: []
    parameters:
      - in: path
        name: task_id
        type: string
        required: true
    responses:
      200:
        description: Task details
      404:
        description: Task not found
    """
    task = get_task(task_id)
    if not task:
        return jsonify({'error': 'Task not found'}), 404

    user = g.current_user
    # Employees can only view their own tasks
    if user['role'] != 'admin' and task.get('assignedTo') != user['userId']:
        return jsonify({'error': 'Access denied'}), 403

    return jsonify({'task': task}), 200


@tasks_bp.route('/api/tasks/<task_id>', methods=['PUT'])
@token_required
def update_existing_task(task_id):
    """
    Update a task. Admin can update all fields, Employee can only update status.
    ---
    tags:
      - Tasks
    security:
      - Bearer: []
    parameters:
      - in: path
        name: task_id
        type: string
        required: true
      - in: body
        name: body
        schema:
          type: object
          properties:
            title:
              type: string
            description:
              type: string
            status:
              type: string
              enum: [pending, in_progress, completed]
            priority:
              type: string
              enum: [low, medium, high, critical]
            dueDate:
              type: string
    responses:
      200:
        description: Task updated successfully
      403:
        description: Access denied
      404:
        description: Task not found
    """
    task = get_task(task_id)
    if not task:
        return jsonify({'error': 'Task not found'}), 404

    user = g.current_user
    data = request.get_json()
    if not data:
        return jsonify({'error': 'Request body is required'}), 400

    if user['role'] == 'admin':
        # Admin can update any field
        allowed_fields = ['title', 'description', 'status', 'priority', 'dueDate', 'assignedTo']
        updates = {k: v for k, v in data.items() if k in allowed_fields and v is not None}
    else:
        # Employee can only update status of their own tasks
        if task.get('assignedTo') != user['userId']:
            return jsonify({'error': 'Access denied'}), 403

        status = data.get('status')
        if not status:
            return jsonify({'error': 'Only status can be updated'}), 400

        valid_statuses = ['pending', 'in_progress', 'completed']
        if status not in valid_statuses:
            return jsonify({'error': f'Status must be one of: {", ".join(valid_statuses)}'}), 400

        updates = {'status': status}

    if not updates:
        return jsonify({'error': 'No valid fields to update'}), 400

    try:
        updated = update_task(task_id, updates)
        return jsonify({
            'message': 'Task updated successfully',
            'task': updated
        }), 200
    except Exception as e:
        logger.error(f"Failed to update task: {str(e)}")
        return jsonify({'error': f'Failed to update task: {str(e)}'}), 500


@tasks_bp.route('/api/tasks/<task_id>', methods=['DELETE'])
@token_required
@admin_required
def delete_existing_task(task_id):
    """
    Delete a task (Admin only).
    ---
    tags:
      - Tasks
    security:
      - Bearer: []
    parameters:
      - in: path
        name: task_id
        type: string
        required: true
    responses:
      200:
        description: Task deleted successfully
      403:
        description: Admin access required
      404:
        description: Task not found
    """
    task = get_task(task_id)
    if not task:
        return jsonify({'error': 'Task not found'}), 404

    try:
        delete_task(task_id)
        return jsonify({'message': 'Task deleted successfully'}), 200
    except Exception as e:
        logger.error(f"Failed to delete task: {str(e)}")
        return jsonify({'error': f'Failed to delete task: {str(e)}'}), 500


@tasks_bp.route('/api/users/employees', methods=['GET'])
@token_required
@admin_required
def list_employees():
    """
    List all employees (Admin only).
    ---
    tags:
      - Users
    security:
      - Bearer: []
    responses:
      200:
        description: List of employees
    """
    try:
        employees = get_all_employees()
        # Remove passwords
        for emp in employees:
            emp.pop('password', None)
        return jsonify({'employees': employees}), 200
    except Exception as e:
        logger.error(f"Failed to list employees: {str(e)}")
        return jsonify({'error': f'Failed to list employees: {str(e)}'}), 500
