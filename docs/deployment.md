For a full-stack agentic automation app with React.js and FastAPI, I recommend a split architecture using AWS Amplify for the React frontend and AWS App Runner (or Amazon ECS Fargate) for the FastAPI backend.
Agentic automation workflows often involve long-running LLM calls, tool executions, and streaming responses (Server-Sent Events or WebSockets). Separating your frontend and backend prevents timeout bottlenecks and lets each layer scale independently.

Why This Architecture Works Best

• No Timeout Limits: Unlike AWS Lambda (which caps at 15 minutes and struggles with persistent streaming connections), AWS App Runner handles long-running HTTP requests and streaming responses smoothly without complex server management.
• Zero Server Maintenance: Both Amplify and App Runner automatically build, deploy, and provision HTTPS certificates directly from your Git repository or container registry.
• Cost-Effective Scaling: App Runner scales down to a minimal baseline when idle and automatically spins up instances during heavy agentic task execution.

Option 1: Managed & Fast (Recommended for Most Builds)

Stack: AWS Amplify (React) + AWS App Runner (FastAPI)

1. Deploy the FastAPI Backend on AWS App Runner

1. Containerize your FastAPI app: Create a Dockerfile in your backend directory using uvicorn or gunicorn with Uvicorn workers.
2. Push to Amazon ECR (or GitHub): Push your Docker image to Amazon Elastic Container Registry (ECR), or connect your GitHub repository directly to App Runner.
3. Create the App Runner Service:
	• Go to the AWS App Runner console and click Create service.
	• Select your source (ECR image or GitHub repo) and choose Automatic deployment triggers.
	• Configure resources: Allocate at least 1 vCPU and 2 GB RAM if your agentic framework (e.g., LangGraph, CrewAI, AutoGen) holds state or embeddings in memory.
	• Add Environment Variables: Input your LLM API keys (OpenAI, Anthropic, Bedrock credentials) and database connection strings (such as your Amazon RDS endpoint).
	• Set the Port: Match the port exposed in your Dockerfile (typically 8000).
4. Copy the Service URL: Once deployed, App Runner gives you a secure https://*.awsapprunner.com endpoint.

2. Deploy the React.js Frontend on AWS Amplify

1. Configure API routing: Set your React app's environment variable (e.g., VITE_API_URL or REACT_APP_API_URL) to point to your new App Runner HTTPS URL. Ensure CORS in FastAPI explicitly allows your Amplify domain.
2. Connect to Amplify: Open AWS Amplify -> Create new app, connect your Git repository, and select your frontend folder (if using a monorepo).
3. Deploy: Add your environment variables in Amplify's build settings and click Save and deploy.