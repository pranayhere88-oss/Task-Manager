# Cloud-Based Task Assignment & Notification System

A production-ready cloud-based task management system built with **Flask**, **AWS DynamoDB**, **AWS SNS**, featuring JWT authentication, role-based access control, and a stunning dark-themed UI.

---

## Architecture

```
                    +--------------------+
                    |    Flask App       |
                    |   (EC2 / Local)    |
                    +---------+----------+
                              |
              +---------------+---------------+
              |               |               |
    +---------v---+  +--------v----+  +-------v--------+
    |  DynamoDB   |  |    SNS      |  |  CloudWatch    |
    |  (Users &   |  | (Email      |  |  (Logging &    |
    |   Tasks)    |  |  Alerts)    |  |   Monitoring)  |
    +-------------+  +-------------+  +----------------+
```

### Tech Stack
- **Backend:** Python 3.x, Flask
- **Database:** Amazon DynamoDB
- **Notifications:** Amazon SNS
- **Auth:** JWT (PyJWT) + bcrypt
- **Frontend:** HTML5, CSS3, Vanilla JavaScript
- **IaC:** AWS CloudFormation
- **API Docs:** Swagger/OpenAPI (Flasgger)

---

## Project Structure

```
Task Manager/
├── app.py                     # Flask entry point
├── config.py                  # Environment configuration
├── requirements.txt           # Python dependencies
├── .env                       # Environment variables (local)
├── .env.example               # Env template
├── cloudformation.yaml        # AWS Infrastructure as Code
├── README.md
│
├── auth/
│   ├── routes.py              # Login, Register, Logout APIs
│   └── decorators.py          # @token_required, @admin_required
│
├── tasks/
│   └── routes.py              # Task CRUD APIs + dashboard routes
│
├── notifications/
│   └── sns_service.py         # SNS notification publisher
│
├── db/
│   ├── dynamodb.py            # DynamoDB CRUD helpers
│   └── init_tables.py         # Table creation script
│
├── static/
│   ├── css/style.css          # Dark theme design system
│   └── js/app.js              # Frontend JavaScript
│
└── templates/
    ├── base.html              # Base layout
    ├── login.html             # Login page
    ├── register.html          # Registration page
    ├── admin_dashboard.html   # Admin dashboard
    └── employee_dashboard.html # Employee dashboard
```

---

## Quick Start (Local Development)

### Prerequisites
- Python 3.9+
- AWS CLI configured (`aws configure`) OR DynamoDB Local
- pip

### 1. Clone & Install

```bash
cd "Task Manager"
pip install -r requirements.txt
```

### 2. Configure Environment

The `.env` file is pre-configured for local development. Edit it for your setup:

```env
AWS_REGION=ap-south-1
AWS_ENDPOINT_URL=http://localhost:8000   # For DynamoDB Local
```

### 3. Set Up DynamoDB Tables

**Option A: Using DynamoDB Local**
```bash
# Download & run DynamoDB Local (Docker)
docker run -p 8000:8000 amazon/dynamodb-local

# Create tables
python db/init_tables.py
```

**Option B: Using AWS DynamoDB**
```bash
# Remove AWS_ENDPOINT_URL from .env, then:
python db/init_tables.py
```

### 4. Run the Application

```bash
python app.py
```

Open **http://localhost:5000** in your browser.

---

## AWS Deployment (EC2)

### 1. Deploy Infrastructure

```bash
aws cloudformation deploy \
  --template-file cloudformation.yaml \
  --stack-name task-manager \
  --parameter-overrides KeyPairName=your-key-pair \
  --capabilities CAPABILITY_NAMED_IAM
```

### 2. Deploy to EC2

```bash
# SSH into your EC2 instance
ssh -i your-key.pem ec2-user@<EC2_IP>

# Install dependencies
sudo yum install python3 python3-pip git -y
git clone <your-repo> && cd task-manager
pip3 install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env: remove AWS_ENDPOINT_URL, set production keys

# Initialize tables
python3 db/init_tables.py

# Run with gunicorn
pip3 install gunicorn
gunicorn -w 4 -b 0.0.0.0:5000 "app:create_app()"
```

### 3. Subscribe to SNS Notifications

```bash
aws sns subscribe \
  --topic-arn <SNS_TOPIC_ARN> \
  --protocol email \
  --notification-endpoint user@example.com
```

---

## API Documentation

Visit **http://localhost:5000/apidocs/** for interactive Swagger UI.

### Endpoints Summary

| Method | Endpoint | Auth | Role | Description |
|--------|----------|------|------|-------------|
| POST | `/api/auth/register` | - | - | Register new user |
| POST | `/api/auth/login` | - | - | Login, get JWT |
| POST | `/api/auth/logout` | - | - | Logout |
| GET | `/api/auth/me` | JWT | Any | Get current user |
| GET | `/api/tasks` | JWT | Any | List tasks |
| POST | `/api/tasks` | JWT | Admin | Create task |
| GET | `/api/tasks/:id` | JWT | Any | Get single task |
| PUT | `/api/tasks/:id` | JWT | Any | Update task |
| DELETE | `/api/tasks/:id` | JWT | Admin | Delete task |
| GET | `/api/users/employees` | JWT | Admin | List employees |
| GET | `/health` | - | - | Health check |

---

## User Roles

### Admin
- Create, edit, delete tasks
- Assign tasks to employees
- View all tasks across the organization
- Filter by status and priority

### Employee
- View only assigned tasks
- Update task status: `Pending` → `In Progress` → `Completed`
- Receive email notification on new assignment

---

## Security Features

- JWT-based authentication with httpOnly cookies
- bcrypt password hashing
- Role-based access control decorators
- Rate limiting (200/day, 50/hour)
- CORS configuration
- No hardcoded AWS credentials (IAM roles)
- Input validation on all endpoints
- Error handling with safe error messages

---

## License

MIT
