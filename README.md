# Code Repository Analyzer

A production-grade service that analyzes GitLab Java repositories, understands code semantics, and provides intelligent Q&A with flow visualization and log analysis capabilities.

## Features

- 🔍 **Code Analysis**: Deep analysis of Java/Spring Boot applications
- 💬 **Intelligent Q&A**: Ask questions about your codebase in natural language
- 📊 **Flow Diagrams**: Visualize code flows with database interactions
- 📝 **Log Analysis**: Analyze error logs and trace back to code
- 🗄️ **Database Integration**: Connect to Oracle for schema analysis

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+ (for frontend)

### Installation

1. **Clone this repository**
```bash
git clone <this-repo-url>
cd code-repo-analyzer
```

2. **Set up Python environment**
```bash
cd backend
python -m venv venv

# Windows
venv\Scripts\activate

# Linux/Mac
source venv/bin/activate

pip install -r requirements.txt
```

3. **Configure your repository**

Edit `backend/config/repo_config.yaml`:
```yaml
gitlab:
  clone_url: "https://gitlab.com/your-org/your-repo.git"
  branch: "main"
  username: "your-username"
  password: "your-access-token"  # Use GitLab Personal Access Token
```

4. **Configure database (optional)**

Edit `backend/config/repo_config.yaml`:
```yaml
oracle:
  host: "your-oracle-host"
  port: 1521
  service_name: "your-service"
  username: "db-user"
  password: "db-password"
```

5. **Run the backend**
```bash
cd backend
uvicorn app.main:app --reload
```

6. **Run the frontend**
```bash
cd frontend
npm install
npm run dev
```

7. **Open in browser**
```
http://localhost:5173
```

## Configuration

All configuration is in `backend/config/repo_config.yaml`. See [Configuration Guide](docs/configuration.md) for details.

## Project Structure

```
code-repo-analyzer/
├── backend/           # Python FastAPI backend
│   ├── app/          # Application code
│   ├── config/       # Configuration files
│   └── tests/        # Unit tests
├── frontend/         # React frontend
└── docs/             # Documentation
```

## Security Notes

⚠️ **Important**: 
- Never commit `repo_config.yaml` with real credentials
- The config file is in `.gitignore` by default
- Use environment variables for production deployments

## License

MIT
