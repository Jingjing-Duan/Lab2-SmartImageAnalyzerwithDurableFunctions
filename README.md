# Lab 2 – Smart Image Analyzer with Azure Durable Functions

## Overview

This project demonstrates how to build a serverless image analysis application using **Azure Durable Functions**. When an image is uploaded to Azure Blob Storage, a Blob Trigger automatically starts a Durable Function orchestration.

The application uses the **Fan-Out/Fan-In** pattern to run multiple image analyses in parallel, generates a combined report, stores the results in Azure Table Storage, and provides an HTTP endpoint to retrieve previous analysis results.

---

## Demo Video Link: https://youtu.be/x0WDUAcsod0

## Architecture

```mermaid
flowchart TD
    Upload(["Image uploaded to Blob Storage<br/>(images container)"])
    Client["blob_trigger<br/><small>Client Function</small>"]
    Orch["image_analyzer_orchestrator<br/><small>Orchestrator</small>"]

    Upload -- "Blob trigger fires" --> Client
    Client -- "Starts orchestrator" --> Orch

    Orch --> Colors["analyze_colors<br/><small>Activity</small>"]
    Orch --> Objects["analyze_objects<br/><small>Activity</small>"]
    Orch --> Text["analyze_text<br/><small>Activity</small>"]
    Orch --> Metadata["analyze_metadata<br/><small>Activity</small>"]

    Colors --> FanIn{{"Fan-In<br/>wait for all results"}}
    Objects --> FanIn
    Text --> FanIn
    Metadata --> FanIn

    FanIn --> Report["generate_report<br/><small>Activity</small>"]
    Report --> Store["store_results<br/><small>Activity</small>"]
    Store --> Done(["Report stored in<br/>Azure Table Storage"])

    Done -. "query results" .-> HTTP["get_results<br/><small>HTTP Function</small>"]

    style Upload fill:#4a9eff,stroke:#2d7ad4,color:#fff
    style Client fill:#f5a623,stroke:#d48b1a,color:#fff
    style Orch fill:#9b59b6,stroke:#7d3c98,color:#fff
    style Colors fill:#2ecc71,stroke:#27ae60,color:#fff
    style Objects fill:#2ecc71,stroke:#27ae60,color:#fff
    style Text fill:#2ecc71,stroke:#27ae60,color:#fff
    style Metadata fill:#2ecc71,stroke:#27ae60,color:#fff
    style FanIn fill:#e67e22,stroke:#d35400,color:#fff
    style Report fill:#1abc9c,stroke:#16a085,color:#fff
    style Store fill:#1abc9c,stroke:#16a085,color:#fff
    style Done fill:#27ae60,stroke:#1e8449,color:#fff
    style HTTP fill:#3498db,stroke:#2980b9,color:#fff
```

---

## Features

- Blob Trigger automatically starts the workflow
- Durable Functions Fan-Out/Fan-In orchestration
- Parallel image analysis
- Color analysis using Pillow
- Image metadata extraction
- Mock object detection
- Mock OCR analysis
- Generate unified analysis report
- Store results in Azure Table Storage
- Retrieve reports through HTTP API

---

## Technologies

- Azure Functions (Python v2)
- Azure Durable Functions
- Azure Blob Storage
- Azure Table Storage
- Pillow
- Python 3.11

---

## Project Structure

```
Lab2-SmartImageAnalyzerwithDurableFunctions
│
├── function_app.py
├── requirements.txt
├── host.json
├── local.settings.json
├── README.md
└── .funcignore
```

---

## Durable Functions Workflow

### Blob Trigger

Automatically starts when an image is uploaded to the **images** container.

### Orchestrator

Implements the **Fan-Out/Fan-In** pattern.

Parallel activities:

- analyze_colors
- analyze_objects
- analyze_text
- analyze_metadata

Sequential activities:

- generate_report
- store_results

---

## Activities

### analyze_colors

Uses Pillow to determine dominant colors in the uploaded image.

### analyze_objects

Mock object detection based on image characteristics.

### analyze_text

Mock OCR analysis.

### analyze_metadata

Extracts:

- image size
- format
- color mode
- EXIF metadata (if available)

### generate_report

Combines all activity results into a single report.

### store_results

Stores the report in Azure Table Storage.

---

## HTTP Endpoint

Retrieve recent analysis results:

```
GET /api/results
```

Retrieve a specific report:

```
GET /api/results/{id}
```

---

## Running Locally

1. Start Azurite

```
azurite
```

2. Install dependencies

```
pip install -r requirements.txt
```

3. Start the Function App

```
func start
```

4. Upload an image to the **images** Blob container.

5. Open

```
http://localhost:7071/api/results
```

---

## Azure Deployment

Publish the project:

```
func azure functionapp publish <FunctionAppName> --build remote
```

---

## Example Result

```json
{
  "fileName": "sample.jpg",
  "summary": {
    "imageSize": "4032x3024",
    "format": "JPEG",
    "dominantColor": "#808080",
    "objectsDetected": 2,
    "hasText": false,
    "isGrayscale": false
  }
}
```

---

## Author

**Jingjing Duan**

Cloud Development and Operations  
Algonquin College
