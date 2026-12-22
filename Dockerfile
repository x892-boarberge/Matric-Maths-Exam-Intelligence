FROM python:3.11-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1 \
    HOME=/tmp MPLCONFIGDIR=/tmp/methodmarker-mpl \
    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
COPY pyproject.toml requirements-analytics.txt ./
COPY deploy/founder/requirements.txt /tmp/founder-requirements.txt
COPY src/ src/
COPY scripts/ scripts/
RUN pip install --no-cache-dir -e . -r requirements-analytics.txt \
    -r /tmp/founder-requirements.txt statsmodels==0.14.6 PyMuPDF==1.28.2
COPY docs/ docs/
COPY data/ data/
COPY reports/ reports/
COPY experiments/ experiments/
COPY tanaka_extensions/ tanaka_extensions/
COPY _tmp_v7_reference_view.html ./
RUN python scripts/restore_exam_page_assets.py --years 2024 2025
RUN groupadd --gid 10001 methodmarker && useradd --uid 10001 --gid 10001 --no-create-home methodmarker
EXPOSE 8080
CMD ["python", "-m", "scripts.hosted_founder"]
