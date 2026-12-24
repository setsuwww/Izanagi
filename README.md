# Izanagi

**Create with purpose. Build with Izanagi.**

Izanagi is a Python web framework designed around the MCRV architecture:

- **Model** — Data structure and database interaction.
- **Controller** — Application logic.
- **Route** — HTTP endpoint definitions.
- **View** — Presentation layer.

Izanagi aims to simplify application development through consistent project structure, useful CLI commands, and developer-friendly conventions.

## Installation

```bash
pip install izanagi
```

## Quick Start

Create a new project:

```bash
izanagi init my-project
```

Run the development server:

```bash
cd my-project
izanagi dev
```

## Architecture

```text
app/
├── Model/
├── Controller/
├── Route/
└── View/
    └── page/
```

## Development

Clone the repository:

```bash
git clone <repository-url>
cd izanagi
```

Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install development dependencies:

```bash
python -m pip install -e ".[dev]"
```

Run tests:

```bash
pytest
```

## License

Izanagi is licensed under the MIT License.
See [LICENSE](LICENSE) for details.
