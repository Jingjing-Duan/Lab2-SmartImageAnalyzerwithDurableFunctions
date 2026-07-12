import io
import json
import logging
import os
import uuid
from datetime import datetime, timezone

import azure.functions as func
import azure.durable_functions as df
from azure.data.tables import TableServiceClient
from PIL import Image
from PIL.ExifTags import TAGS


# Create the Durable Functions application
myApp = df.DFApp(http_auth_level=func.AuthLevel.ANONYMOUS)

TABLE_NAME = "ImageAnalysisResults"


def get_table_client():
    """Create and return the Azure Table Storage client."""
    connection_string = os.environ["ImageStorageConnection"]

    table_service = TableServiceClient.from_connection_string(
        connection_string
    )

    table_service.create_table_if_not_exists(TABLE_NAME)

    return table_service.get_table_client(TABLE_NAME)


# =============================================================================
# 1. BLOB TRIGGER
# =============================================================================

@myApp.blob_trigger(
    arg_name="myblob",
    path="images/{name}",
    connection="ImageStorageConnection"
)
@myApp.durable_client_input(client_name="client")
async def blob_trigger(
    myblob: func.InputStream,
    client
):
    """Start the orchestration when an image is uploaded."""

    blob_name = myblob.name
    blob_bytes = myblob.read()
    blob_size_kb = round(len(blob_bytes) / 1024, 2)

    logging.info(
        "New image detected: %s (%s KB)",
        blob_name,
        blob_size_kb
    )

    input_data = {
        "blob_name": blob_name,
        "blob_bytes": list(blob_bytes),
        "blob_size_kb": blob_size_kb
    }

    instance_id = await client.start_new(
        "image_analyzer_orchestrator",
        client_input=input_data
    )

    logging.info(
        "Started orchestration %s for %s",
        instance_id,
        blob_name
    )


# =============================================================================
# 2. ORCHESTRATOR
# =============================================================================

@myApp.orchestration_trigger(context_name="context")
def image_analyzer_orchestrator(
    context: df.DurableOrchestrationContext
):
    """Run four image analyses in parallel and store the final report."""

    input_data = context.get_input()

    analysis_tasks = [
        context.call_activity("analyze_colors", input_data),
        context.call_activity("analyze_objects", input_data),
        context.call_activity("analyze_text", input_data),
        context.call_activity("analyze_metadata", input_data)
    ]

    # Fan-in: wait for all four activities
    results = yield context.task_all(analysis_tasks)

    report_input = {
        "blob_name": input_data["blob_name"],
        "colors": results[0],
        "objects": results[1],
        "text": results[2],
        "metadata": results[3]
    }

    # Chaining: generate report after analysis finishes
    report = yield context.call_activity(
        "generate_report",
        report_input
    )

    # Chaining: store report after it is generated
    stored_record = yield context.call_activity(
        "store_results",
        report
    )

    return stored_record


# =============================================================================
# 3. ANALYZE COLORS
# =============================================================================

@myApp.activity_trigger(input_name="inputData")
def analyze_colors(inputData: dict):
    """Extract dominant colors from the image."""

    logging.info("Analyzing image colors")

    try:
        image_bytes = bytes(inputData["blob_bytes"])

        with Image.open(io.BytesIO(image_bytes)) as image:
            if image.mode != "RGB":
                image = image.convert("RGB")

            small_image = image.resize((50, 50))
            pixels = list(small_image.getdata())

        color_counts = {}

        for red, green, blue in pixels:
            grouped_color = (
                red // 32 * 32,
                green // 32 * 32,
                blue // 32 * 32
            )

            color_counts[grouped_color] = (
                color_counts.get(grouped_color, 0) + 1
            )

        sorted_colors = sorted(
            color_counts.items(),
            key=lambda item: item[1],
            reverse=True
        )

        dominant_colors = []

        for (red, green, blue), count in sorted_colors[:5]:
            dominant_colors.append({
                "hex": f"#{red:02x}{green:02x}{blue:02x}",
                "rgb": {
                    "r": red,
                    "g": green,
                    "b": blue
                },
                "percentage": round(
                    count / len(pixels) * 100,
                    1
                )
            })

        grayscale_pixels = sum(
            1
            for red, green, blue in pixels
            if abs(red - green) < 30
            and abs(green - blue) < 30
        )

        is_grayscale = (
            grayscale_pixels / len(pixels) > 0.9
        )

        return {
            "dominantColors": dominant_colors,
            "isGrayscale": is_grayscale,
            "totalPixelsSampled": len(pixels)
        }

    except Exception as error:
        logging.exception("Color analysis failed")

        return {
            "dominantColors": [],
            "isGrayscale": False,
            "totalPixelsSampled": 0,
            "error": str(error)
        }


# =============================================================================
# 4. ANALYZE OBJECTS — MOCK
# =============================================================================

@myApp.activity_trigger(input_name="inputData")
def analyze_objects(inputData: dict):
    """Simulate object detection based on image dimensions."""

    logging.info("Analyzing image objects")

    try:
        image_bytes = bytes(inputData["blob_bytes"])

        with Image.open(io.BytesIO(image_bytes)) as image:
            width, height = image.size

        detected_objects = []

        if width > height:
            detected_objects.append({
                "name": "landscape",
                "confidence": 0.85
            })

        elif height > width:
            detected_objects.append({
                "name": "portrait",
                "confidence": 0.82
            })

        else:
            detected_objects.append({
                "name": "square composition",
                "confidence": 0.90
            })

        if width * height > 1_000_000:
            detected_objects.append({
                "name": "high-resolution scene",
                "confidence": 0.78
            })

        detected_objects.append({
            "name": "digital image",
            "confidence": 0.99
        })

        return {
            "objects": detected_objects,
            "objectCount": len(detected_objects),
            "note": (
                "Mock analysis - replace with Azure Computer "
                "Vision for real object detection"
            )
        }

    except Exception as error:
        logging.exception("Object analysis failed")

        return {
            "objects": [],
            "objectCount": 0,
            "error": str(error)
        }


# =============================================================================
# 5. ANALYZE TEXT — MOCK OCR
# =============================================================================

@myApp.activity_trigger(input_name="inputData")
def analyze_text(inputData: dict):
    """Simulate OCR text analysis."""

    logging.info("Analyzing image text")

    try:
        image_bytes = bytes(inputData["blob_bytes"])

        # Verify that the uploaded data is a valid image
        with Image.open(io.BytesIO(image_bytes)) as image:
            image.verify()

        return {
            "hasText": False,
            "extractedText": "",
            "confidence": 0.0,
            "language": "unknown",
            "note": (
                "Mock OCR - replace with Azure Computer Vision "
                "Read API for real text extraction"
            )
        }

    except Exception as error:
        logging.exception("Text analysis failed")

        return {
            "hasText": False,
            "extractedText": "",
            "confidence": 0.0,
            "language": "unknown",
            "error": str(error)
        }


# =============================================================================
# 6. ANALYZE METADATA
# =============================================================================

@myApp.activity_trigger(input_name="inputData")
def analyze_metadata(inputData: dict):
    """Extract real image metadata using Pillow."""

    logging.info("Analyzing image metadata")

    try:
        image_bytes = bytes(inputData["blob_bytes"])
        blob_size_kb = inputData["blob_size_kb"]

        with Image.open(io.BytesIO(image_bytes)) as image:
            width, height = image.size
            image_format = image.format or "Unknown"
            image_mode = image.mode

            exif_data = {}

            try:
                raw_exif = image.getexif()

                if raw_exif:
                    for tag_id, value in raw_exif.items():
                        tag_name = TAGS.get(tag_id, str(tag_id))

                        if isinstance(value, (str, int, float)):
                            exif_data[str(tag_name)] = str(value)

            except Exception:
                logging.warning(
                    "EXIF data could not be read"
                )

        total_pixels = width * height

        return {
            "width": width,
            "height": height,
            "format": image_format,
            "mode": image_mode,
            "totalPixels": total_pixels,
            "megapixels": round(
                total_pixels / 1_000_000,
                2
            ),
            "sizeKB": blob_size_kb,
            "aspectRatio": f"{width}:{height}",
            "hasExifData": len(exif_data) > 0,
            "exifData": exif_data
        }

    except Exception as error:
        logging.exception("Metadata analysis failed")

        return {
            "width": 0,
            "height": 0,
            "format": "Unknown",
            "error": str(error)
        }


# =============================================================================
# 7. GENERATE REPORT
# =============================================================================

@myApp.activity_trigger(input_name="reportData")
def generate_report(reportData: dict):
    """Combine all four analysis results into one report."""

    logging.info("Generating combined image report")

    blob_name = reportData["blob_name"]
    file_name = blob_name.split("/")[-1]

    colors = reportData["colors"]
    objects = reportData["objects"]
    text = reportData["text"]
    metadata = reportData["metadata"]

    dominant_colors = colors.get(
        "dominantColors",
        []
    )

    dominant_color = (
        dominant_colors[0]["hex"]
        if dominant_colors
        else "N/A"
    )

    report = {
        "id": str(uuid.uuid4()),
        "fileName": file_name,
        "blobPath": blob_name,
        "analyzedAt": datetime.now(
            timezone.utc
        ).isoformat(),
        "analyses": {
            "colors": colors,
            "objects": objects,
            "text": text,
            "metadata": metadata
        },
        "summary": {
            "imageSize": (
                f"{metadata.get('width', 0)}"
                f"x{metadata.get('height', 0)}"
            ),
            "format": metadata.get(
                "format",
                "Unknown"
            ),
            "dominantColor": dominant_color,
            "objectsDetected": objects.get(
                "objectCount",
                0
            ),
            "hasText": text.get(
                "hasText",
                False
            ),
            "isGrayscale": colors.get(
                "isGrayscale",
                False
            )
        }
    }

    logging.info(
        "Report generated with ID: %s",
        report["id"]
    )

    return report


# =============================================================================
# 8. STORE RESULTS
# =============================================================================

@myApp.activity_trigger(input_name="report")
def store_results(report: dict):
    """Store the final report in Azure Table Storage."""

    logging.info(
        "Storing analysis results for %s",
        report["fileName"]
    )

    try:
        table_client = get_table_client()

        entity = {
            "PartitionKey": "ImageAnalysis",
            "RowKey": report["id"],
            "FileName": report["fileName"],
            "BlobPath": report["blobPath"],
            "AnalyzedAt": report["analyzedAt"],
            "Summary": json.dumps(
                report["summary"]
            ),
            "ColorAnalysis": json.dumps(
                report["analyses"]["colors"]
            ),
            "ObjectAnalysis": json.dumps(
                report["analyses"]["objects"]
            ),
            "TextAnalysis": json.dumps(
                report["analyses"]["text"]
            ),
            "MetadataAnalysis": json.dumps(
                report["analyses"]["metadata"]
            )
        }

        table_client.upsert_entity(entity)

        logging.info(
            "Results stored with ID: %s",
            report["id"]
        )

        return {
            "id": report["id"],
            "fileName": report["fileName"],
            "status": "stored",
            "analyzedAt": report["analyzedAt"],
            "summary": report["summary"]
        }

    except Exception as error:
        logging.exception(
            "Failed to store analysis results"
        )

        return {
            "id": report.get("id", "unknown"),
            "fileName": report.get(
                "fileName",
                "unknown"
            ),
            "status": "error",
            "error": str(error)
        }


# =============================================================================
# 9. HTTP ENDPOINT
# =============================================================================

@myApp.route(
    route="results/{id?}",
    methods=["GET"]
)
def get_results(
    req: func.HttpRequest
) -> func.HttpResponse:
    """Retrieve stored image analysis results."""

    logging.info("Get results endpoint called")

    try:
        table_client = get_table_client()
        result_id = req.route_params.get("id")

        if result_id:
            try:
                entity = table_client.get_entity(
                    partition_key="ImageAnalysis",
                    row_key=result_id
                )

                result = {
                    "id": entity["RowKey"],
                    "fileName": entity["FileName"],
                    "blobPath": entity["BlobPath"],
                    "analyzedAt": entity["AnalyzedAt"],
                    "summary": json.loads(
                        entity["Summary"]
                    ),
                    "analyses": {
                        "colors": json.loads(
                            entity["ColorAnalysis"]
                        ),
                        "objects": json.loads(
                            entity["ObjectAnalysis"]
                        ),
                        "text": json.loads(
                            entity["TextAnalysis"]
                        ),
                        "metadata": json.loads(
                            entity["MetadataAnalysis"]
                        )
                    }
                }

                return func.HttpResponse(
                    body=json.dumps(
                        result,
                        indent=2
                    ),
                    mimetype="application/json",
                    status_code=200
                )

            except Exception:
                return func.HttpResponse(
                    body=json.dumps({
                        "error": (
                            f"Result not found: "
                            f"{result_id}"
                        )
                    }),
                    mimetype="application/json",
                    status_code=404
                )

        try:
            limit = int(
                req.params.get("limit", "10")
            )

            if limit < 1:
                limit = 10

            limit = min(limit, 100)

        except ValueError:
            return func.HttpResponse(
                body=json.dumps({
                    "error": (
                        "The limit parameter must "
                        "be a number."
                    )
                }),
                mimetype="application/json",
                status_code=400
            )

        entities = table_client.query_entities(
            query_filter=(
                "PartitionKey eq 'ImageAnalysis'"
            )
        )

        results = []

        for entity in entities:
            results.append({
                "id": entity["RowKey"],
                "fileName": entity["FileName"],
                "analyzedAt": entity["AnalyzedAt"],
                "summary": json.loads(
                    entity["Summary"]
                )
            })

        results.sort(
            key=lambda item: item["analyzedAt"],
            reverse=True
        )

        results = results[:limit]

        return func.HttpResponse(
            body=json.dumps({
                "count": len(results),
                "results": results
            }, indent=2),
            mimetype="application/json",
            status_code=200
        )

    except Exception as error:
        logging.exception(
            "Failed to retrieve analysis results"
        )

        return func.HttpResponse(
            body=json.dumps({
                "error": str(error)
            }),
            mimetype="application/json",
            status_code=500
        )