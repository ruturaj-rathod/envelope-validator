# Envelope Validator

## Setup

### Using Docker

1. Copy `.env.example`, rename it to `.env`, and populate the required environment variables.
2. To use the mock LLM, leave the `LLM_API` or `LLM_API_KEY` variables empty. This will automatically route calls to the mock LLM instead of making actual API calls.
3. Start the service by running:
   ```bash
   docker compose up -d
   ```
4. Access the API documentation at [http://localhost:8000/docs](http://localhost:8000/docs).

### Manual Setup

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/) on your machine.
2. Create a virtual environment:
   ```bash
   uv venv
   ```
3. Install dependencies:
   ```bash
   uv sync
   # Note: If you want to run test cases, install with extras:
   # uv sync --all-extras
   ```
4. Run the service:
   ```bash
   uv run uvicorn main:app --reload --host 0.0.0.0 --port 8000
   ```
5. Run test cases:
   ```bash
   uv run pytest
   ```

## Design Choices

As per the requirements, **Pydantic** was used for robust input validation. 

For the overall architecture and folder structure, the project follow an MVC-like pattern to ensure a clear separation of concerns:
- **`routes/`**: Contains the FastAPI path operations (controllers).
- **`services/`**: Encapsulates the core business and processing logic.
- **`schema/`**: Pydantic data models for request/response validation.
- **`utils/`**: Contains shared helper functions.
- **`core/`**: Manages application-level settings and configuration.

A key design decision was made to keep the logic for the `/validate` and `/match` APIs decoupled into separate sub-services. Because the `/process` endpoint acts as a pipeline combining validation and matching, keeping these services isolated makes it very easy to compose the pipeline cleanly within the `/process` route without duplicating logic. Throughout the development process, adhere to the SOLID principles.