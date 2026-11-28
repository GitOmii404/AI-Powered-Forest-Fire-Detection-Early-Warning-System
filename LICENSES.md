# Open Source & Data Licensing Directory

This document details the legal licensing, copyright ownership, exact source URLs, retrieval dates, and commercial restrictions governing all Machine Learning models, datasets, and external API data dependencies utilized within **Ignis Control**.

---

## Summary Matrix

| Dependency | Type | Stated License | Commercial Restriction Status | Action Required for Commercial Use | Source URL | Retrieval Date |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Ultralytics YOLO11** | ML Framework & Model Weights | **AGPL-3.0** / Commercial | **RESTRICTED** (Copyleft) | Open-source application under AGPL-3.0 or purchase Enterprise License | [github.com/ultralytics/ultralytics/blob/main/LICENSE](https://github.com/ultralytics/ultralytics/blob/main/LICENSE) | 2026-10-29 |
| **D-Fire Dataset** | CV Fire/Smoke Image Dataset | **CC0 1.0 Universal** (Annotations only) | **RESTRICTED / UNVERIFIED** (Raw Images) | Train on commercial-licensed imagery; images scraped with unverified licenses | [github.com/gaiasd/DFireDataset/blob/main/LICENSE](https://github.com/gaiasd/DFireDataset/blob/main/LICENSE) | 2026-10-29 |
| **NASA FIRMS** | Satellite Active Fire Detections | **NASA Open Data Policy** | **UNRESTRICTED** | Mandatory citation & attribution in notices | [earthdata.nasa.gov/learn/use-data/data-use-policy](https://www.earthdata.nasa.gov/learn/use-data/data-use-policy) | 2026-10-29 |
| **Open-Meteo API** | Historical & Live Weather Data | **CC-BY 4.0** (Data) / **AGPL-3.0** (Server) | **RESTRICTED** (Free Tier) | Purchase Open-Meteo Commercial API plan or self-host server | [open-meteo.com/en/terms](https://open-meteo.com/en/terms) | 2026-10-29 |
| **FastAPI / SQLAlchemy / Scikit-Learn** | Core Backend & ML Stack | **MIT / BSD-3-Clause** | **UNRESTRICTED** | Standard permissive software attribution | Permissive Repositories (see below) | 2026-10-29 |

---

## 1. Ultralytics YOLO11 (`ultralytics`)

- **Copyright**: Ultralytics Inc.
- **License**: GNU Affero General Public License v3.0 (AGPL-3.0) with dual-licensing commercial options.
- **Exact Source URL**: [https://github.com/ultralytics/ultralytics/blob/main/LICENSE](https://github.com/ultralytics/ultralytics/blob/main/LICENSE)
- **Commercial Licensing Reference**: [https://www.ultralytics.com/license](https://www.ultralytics.com/license)
- **Date Retrieved**: 2026-10-29
- **Commercial Restrictions**:
  - **YES — RESTRICTED FOR PROPRIETARY COMMERCIAL SOFTWARE**:
    - Under the AGPL-3.0, any entity that runs the software as a network service (SaaS) or distributes it must make the complete corresponding source code of the entire solution freely available under the AGPL-3.0 license.
    - If you intend to integrate YOLO11 into closed-source commercial software, proprietary cloud platforms, edge camera appliances, or services without releasing the surrounding intellectual property under AGPL-3.0, you **must acquire an Ultralytics Commercial Enterprise License** directly from Ultralytics.

---

## 2. D-Fire Dataset (`gaiasd/DFireDataset`)

- **Authors / Creators**: Gaia (Solutions on Demand) & contributors.
- **Stated License**: Creative Commons Zero v1.0 Universal (CC0 1.0) Public Domain Dedication.
- **Exact Source URL**: [https://github.com/gaiasd/DFireDataset/blob/main/LICENSE](https://github.com/gaiasd/DFireDataset/blob/main/LICENSE)
- **Repository**: [https://github.com/gaiasd/DFireDataset](https://github.com/gaiasd/DFireDataset)
- **Date Retrieved**: 2026-10-29
- **Commercial Restrictions & Copyright Scope Warning**:
  > [!WARNING]
  > **CC0 Dedication Covers Annotations Only — Raw Scraped Images Unverified**:
  > - The CC0 1.0 Universal waiver applied by the D-Fire repository creators legally covers **only** the compilation, bounding-box coordinate annotations, and dataset label files (`.txt`).
  > - The photographic frames and video snippets themselves were scraped and aggregated from public web sources, video sharing platforms, news broadcasts, and online search engines **without verified copyright releases or licensing provenance from the original image creators**.
  > - Consequently, deploying a production computer vision model trained on D-Fire images in commercial enterprise applications carries third-party copyright infringement risk. Commercial systems should replace or validate D-Fire images with fully licensed or proprietary wildfire camera feeds.

---

## 3. NASA FIRMS (Fire Information for Resource Management System)

- **Provider**: National Aeronautics and Space Administration (NASA) Earth Science Data and Information System (ESDIS) / LANCE.
- **Data Products**: VIIRS 375m active fire detections (Suomi-NPP, NOAA-20, NOAA-21) and MODIS 1km detections.
- **License**: NASA Earth Science Open Data & Information Policy (U.S. Public Domain).
- **Exact Source URL**: [https://www.earthdata.nasa.gov/learn/use-data/data-use-policy](https://www.earthdata.nasa.gov/learn/use-data/data-use-policy)
- **FIRMS Citation Terms**: [https://earthdata.nasa.gov/data/tools/firms/faq#citation](https://earthdata.nasa.gov/data/tools/firms/faq#citation)
- **Date Retrieved**: 2026-10-29
- **Commercial Restrictions**:
  - **NO — UNRESTRICTED**:
    - NASA data is fully and openly available for commercial, academic, governmental, and private applications at zero licensing cost.
    - Commercial value-added service providers, insurance analytics platforms, and early-warning systems may freely consume and monetize derivative works.
  - **Mandatory Attribution**:
    - Any product or publication utilizing NASA FIRMS data must include the standard acknowledgement:
      > *"We acknowledge the use of data and/or imagery from NASA's Fire Information for Resource Management System (FIRMS) (https://earthdata.nasa.gov/firms)."*

---

## 4. Open-Meteo Weather API

- **Provider**: Open-Meteo GmbH.
- **Data License**: Creative Commons Attribution 4.0 International (CC-BY 4.0).
- **Server Code License**: GNU Affero General Public License v3.0 (AGPL-3.0).
- **Exact Terms Source URL**: [https://open-meteo.com/en/terms](https://open-meteo.com/en/terms)
- **Open-Meteo Repository License**: [https://github.com/open-meteo/open-meteo/blob/main/LICENSE](https://github.com/open-meteo/open-meteo/blob/main/LICENSE)
- **Date Retrieved**: 2026-10-29
- **Commercial Restrictions**:
  - **YES — RESTRICTED ON FREE PUBLIC API ENDPOINTS**:
    - The free public endpoints (`api.open-meteo.com`) are strictly limited to **non-commercial** usage (personal research, open scientific studies, and non-monetized projects under 10,000 calls/day).
    - Commercial deployments (including corporate operations, monetized SaaS platforms, websites showing ads, or enterprise IoT monitoring) **require a paid Open-Meteo commercial subscription** (API Standard, Professional, or Enterprise) or deploying your own self-hosted instance of their open-source AGPL-3.0 server.
  - **Attribution Requirement**:
    - Attribution is mandatory under CC-BY 4.0:
      > *"Weather data by Open-Meteo.com under CC-BY 4.0."*

---

## 5. Permissive Core Stack Dependencies

The following foundational libraries are distributed under standard permissive licenses with **no commercial use restrictions**:

| Package | License | Exact Source URL | Date Retrieved |
| :--- | :--- | :--- | :--- |
| **FastAPI** | MIT License | [github.com/fastapi/fastapi/blob/master/LICENSE](https://github.com/fastapi/fastapi/blob/master/LICENSE) | 2026-10-29 |
| **Starlette** | BSD-3-Clause | [github.com/encode/starlette/blob/master/LICENSE.md](https://github.com/encode/starlette/blob/master/LICENSE.md) | 2026-10-29 |
| **Pydantic** | MIT License | [github.com/pydantic/pydantic/blob/main/LICENSE](https://github.com/pydantic/pydantic/blob/main/LICENSE) | 2026-10-29 |
| **SQLAlchemy** | MIT License | [github.com/sqlalchemy/sqlalchemy/blob/main/LICENSE](https://github.com/sqlalchemy/sqlalchemy/blob/main/LICENSE) | 2026-10-29 |
| **Alembic** | MIT License | [github.com/sqlalchemy/alembic/blob/main/LICENSE](https://github.com/sqlalchemy/alembic/blob/main/LICENSE) | 2026-10-29 |
| **Scikit-Learn** | BSD-3-Clause | [github.com/scikit-learn/scikit-learn/blob/main/COPYING](https://github.com/scikit-learn/scikit-learn/blob/main/COPYING) | 2026-10-29 |
| **NumPy** | BSD-3-Clause | [github.com/numpy/numpy/blob/main/LICENSE.txt](https://github.com/numpy/numpy/blob/main/LICENSE.txt) | 2026-10-29 |
| **Joblib** | BSD-3-Clause | [github.com/joblib/joblib/blob/master/LICENSE.txt](https://github.com/joblib/joblib/blob/master/LICENSE.txt) | 2026-10-29 |
| **OpenCV** (`opencv-python-headless`) | Apache 2.0 | [github.com/opencv/opencv/blob/4.x/LICENSE](https://github.com/opencv/opencv/blob/4.x/LICENSE) | 2026-10-29 |
| **Eclipse Paho MQTT** | EPL-2.0 / EDL-1.0 | [github.com/eclipse/paho.mqtt.python/blob/master/LICENSE.txt](https://github.com/eclipse/paho.mqtt.python/blob/master/LICENSE.txt) | 2026-10-29 |
| **React** | MIT License | [github.com/facebook/react/blob/main/LICENSE](https://github.com/facebook/react/blob/main/LICENSE) | 2026-10-29 |
| **Vite** | MIT License | [github.com/vitejs/vite/blob/main/LICENSE](https://github.com/vitejs/vite/blob/main/LICENSE) | 2026-10-29 |
| **Tailwind CSS** | MIT License | [github.com/tailwindlabs/tailwindcss/blob/master/LICENSE](https://github.com/tailwindlabs/tailwindcss/blob/master/LICENSE) | 2026-10-29 |
