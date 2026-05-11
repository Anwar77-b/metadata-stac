"""
STAC metadata generation logic for ECW raster tiles.

Ported from the original PyQt5 embedded script. Uses GDAL to read
geospatial metadata from ECW files and produces STAC 1.0.0 Item JSON.
"""

import os
import json
from dataclasses import dataclass, field
from typing import Optional

from osgeo import gdal, osr


EO_BANDS = [
    {"name": "red", "common_name": "red"},
    {"name": "green", "common_name": "green"},
    {"name": "blue", "common_name": "blue"},
]


@dataclass
class StacConfig:
    """All user-provided metadata for STAC generation."""

    collection_id: str = "sentinel-2-rgb-tiles"
    acquisition_date: str = ""
    start_date: str = ""
    end_date: str = ""
    platform: str = "sentinel-2a"
    constellation: str = "sentinel-2"
    mission: str = "S2"
    instruments: list[str] = field(default_factory=lambda: ["MSI"])
    cloud_cover: float = 0.0
    gsd: str = ""
    description: str = "Sentinel-2 orthorectified RGB image"
    product_level: str = "L1C"
    sat_id: str = ""
    rd_type: str = "rgb"
    providers: list[dict] = field(default_factory=list)


def parse_gsd_value(gsd_text: str) -> Optional[float]:
    """Parse user-entered GSD string (e.g. '10m', '0.5 meters') to float."""
    if not gsd_text:
        return None

    value = gsd_text.strip().lower()
    for unit in ("meters", "meter", "metres", "metre", "m"):
        value = value.replace(unit, "")
    value = value.strip()

    if not value:
        return None

    try:
        return float(value)
    except ValueError:
        return None


def get_epsg(dataset) -> Optional[int]:
    """Extract EPSG code from dataset projection."""
    projection = dataset.GetProjection()
    if not projection:
        return None

    srs = osr.SpatialReference()
    srs.ImportFromWkt(projection)
    srs.AutoIdentifyEPSG()

    code = srs.GetAuthorityCode(None)
    return int(code) if code else None


def get_projected_bbox(dataset) -> list[float]:
    """Get the bounding box in the dataset's native CRS."""
    gt = dataset.GetGeoTransform()
    if gt is None:
        raise ValueError("No geotransform found in dataset")

    x_min = gt[0]
    y_max = gt[3]
    x_max = x_min + dataset.RasterXSize * gt[1]
    y_min = y_max + dataset.RasterYSize * gt[5]

    return [x_min, y_min, x_max, y_max]


def reproject_bbox_to_wgs84(dataset, proj_bbox: list[float]) -> tuple[list[float], dict]:
    """Reproject bbox to WGS84 and return (bbox, geometry)."""
    projection = dataset.GetProjection()
    x_min, y_min, x_max, y_max = proj_bbox

    if not projection:
        geometry = {
            "type": "Polygon",
            "coordinates": [[
                [x_min, y_min],
                [x_max, y_min],
                [x_max, y_max],
                [x_min, y_max],
                [x_min, y_min],
            ]],
        }
        return proj_bbox, geometry

    source = osr.SpatialReference()
    source.ImportFromWkt(projection)

    target = osr.SpatialReference()
    target.ImportFromEPSG(4326)

    source.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    target.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)

    transform = osr.CoordinateTransformation(source, target)

    points = [
        transform.TransformPoint(x_min, y_min),
        transform.TransformPoint(x_max, y_min),
        transform.TransformPoint(x_max, y_max),
        transform.TransformPoint(x_min, y_max),
    ]

    coords = [[p[0], p[1]] for p in points]

    bbox = [
        min(c[0] for c in coords),
        min(c[1] for c in coords),
        max(c[0] for c in coords),
        max(c[1] for c in coords),
    ]

    geometry = {
        "type": "Polygon",
        "coordinates": [[
            coords[0],
            coords[1],
            coords[2],
            coords[3],
            coords[0],
        ]],
    }

    return bbox, geometry


def get_gsd_from_dataset(dataset) -> float:
    """Get ground sample distance from geotransform pixel size."""
    gt = dataset.GetGeoTransform()
    return abs(gt[1])


def get_raster_bands(dataset) -> list[dict]:
    """Extract per-band data type and statistics."""
    raster_bands = []

    for i in range(1, dataset.RasterCount + 1):
        band = dataset.GetRasterBand(i)
        gdal_type = gdal.GetDataTypeName(band.DataType).lower()

        data_type = "uint8" if gdal_type == "byte" else gdal_type

        try:
            stats = band.GetStatistics(True, True)
            minimum = stats[0]
            maximum = stats[1]
        except Exception:
            minimum = None
            maximum = None

        raster_bands.append({
            "data_type": data_type,
            "statistics": {
                "minimum": minimum,
                "maximum": maximum,
            },
        })

    return raster_bands


def create_stac_item(image_path: str, config: StacConfig, output_folder: str) -> dict:
    """
    Generate a STAC Item dict for a single ECW file.

    Args:
        image_path: Absolute path to the .ecw file.
        config: User-provided metadata configuration.
        output_folder: Where the JSON will be written (used for relative href).

    Returns:
        The STAC Item as a dict.

    Raises:
        ValueError: If the file cannot be opened by GDAL.
    """
    dataset = gdal.Open(image_path)
    if dataset is None:
        raise ValueError(f"GDAL cannot open file: {image_path}")

    item_id = os.path.splitext(os.path.basename(image_path))[0]

    proj_bbox = get_projected_bbox(dataset)
    bbox, geometry = reproject_bbox_to_wgs84(dataset, proj_bbox)

    epsg = get_epsg(dataset)

    manual_gsd = parse_gsd_value(config.gsd)
    gsd = manual_gsd if manual_gsd is not None else get_gsd_from_dataset(dataset)

    raster_bands = get_raster_bands(dataset)

    # Compute relative asset href
    try:
        relative_path = os.path.relpath(image_path, output_folder)
        asset_href = os.path.normpath(relative_path).replace("\\", "/")
    except Exception:
        asset_href = os.path.normpath(image_path).replace("\\", "/")

    stac_item = {
        "type": "Feature",
        "stac_version": "1.0.0",
        "stac_extensions": [
            "https://stac-extensions.github.io/eo/v1.1.0/schema.json",
            "https://stac-extensions.github.io/projection/v1.0.0/schema.json",
            "https://stac-extensions.github.io/raster/v1.1.0/schema.json",
        ],
        "id": item_id,
        "collection": config.collection_id,
        "geometry": geometry,
        "bbox": bbox,
        "properties": {
            "datetime": config.acquisition_date,
            "start_datetime": config.start_date,
            "end_datetime": config.end_date,
            "platform": config.platform,
            "constellation": config.constellation,
            "mission": config.mission,
            "instruments": config.instruments,
            "eo:cloud_cover": config.cloud_cover,
            "gsd": gsd,
            "proj:epsg": epsg,
            "title": item_id,
            "description": config.description,
            "rd:product_level": config.product_level,
            "rd:sat_id": config.sat_id,
            "rd:type": config.rd_type,
            "providers": config.providers,
        },
        "assets": {
            "ecw": {
                "href": asset_href,
                "type": "image/x-ecw",
                "roles": ["data"],
                "eo:bands": EO_BANDS[: dataset.RasterCount],
                "raster:bands": raster_bands,
            }
        },
        "links": [
            {
                "rel": "self",
                "href": f"./{item_id}.json",
                "type": "application/geo+json",
            },
            {
                "rel": "collection",
                "href": "./collection.json",
                "type": "application/json",
            },
            {
                "rel": "root",
                "href": "./catalog.json",
                "type": "application/json",
            },
        ],
    }

    dataset = None  # Close GDAL dataset
    return stac_item


def process_folder(
    input_folder: str,
    output_folder: str,
    config: StacConfig,
    on_progress=None,
) -> list[str]:
    """
    Process all ECW files in a folder and write STAC Item JSONs.

    Args:
        input_folder: Path containing .ecw files.
        output_folder: Where to write .json outputs.
        config: STAC metadata configuration.
        on_progress: Optional callback(message: str) for logging.

    Returns:
        List of generated item IDs.
    """

    def log(msg: str):
        if on_progress:
            on_progress(msg)

    if not os.path.isdir(input_folder):
        raise FileNotFoundError(f"Input folder does not exist: {input_folder}")

    os.makedirs(output_folder, exist_ok=True)

    files = [f for f in os.listdir(input_folder) if f.lower().endswith(".ecw")]

    if not files:
        log("No ECW files found in the input folder.")
        return []

    log(f"Found {len(files)} ECW file(s). Starting processing...")

    generated_ids = []

    for filename in files:
        image_path = os.path.join(input_folder, filename)
        log(f"Processing: {filename}")

        try:
            stac_item = create_stac_item(image_path, config, output_folder)
            item_id = stac_item["id"]

            output_path = os.path.join(output_folder, f"{item_id}.json")
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(stac_item, f, indent=2)

            generated_ids.append(item_id)
            log(f"Created: {item_id}.json")

        except Exception as e:
            log(f"FAILED: {filename} — {e}")

    log(f"Done. Generated {len(generated_ids)} STAC item(s).")
    return generated_ids
