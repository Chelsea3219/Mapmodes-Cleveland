# Dockerfile for Walk Graph Processing Lambda Function with OSMnx
# Uses AWS Lambda Python 3.12 base image with geospatial dependencies

FROM public.ecr.aws/lambda/python:3.12

# Install system dependencies required for geospatial libraries
# These are needed for GEOS, GDAL, and other geospatial tools
RUN dnf update -y && \
    dnf install -y \
    gcc \
    gcc-c++ \
    make \
    cmake \
    wget \
    tar \
    gzip \
    bzip2 \
    sqlite-devel \
    libtiff-devel \
    libcurl-devel \
    && dnf clean all

# Install GEOS (required for shapely/geopandas)
RUN cd /tmp && \
    wget http://download.osgeo.org/geos/geos-3.11.2.tar.bz2 && \
    tar xjf geos-3.11.2.tar.bz2 && \
    cd geos-3.11.2 && \
    mkdir build && cd build && \
    cmake -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr .. && \
    make -j$(nproc) && \
    make install && \
    cd /tmp && rm -rf geos-3.11.2*

# Install PROJ (required for coordinate transformations)
RUN cd /tmp && \
    wget https://download.osgeo.org/proj/proj-9.2.1.tar.gz && \
    tar xzf proj-9.2.1.tar.gz && \
    cd proj-9.2.1 && \
    mkdir build && cd build && \
    cmake -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr .. && \
    make -j$(nproc) && \
    make install && \
    cd /tmp && rm -rf proj-9.2.1*

# Set library path for shared libraries
ENV LD_LIBRARY_PATH=/usr/lib64:/usr/lib:${LD_LIBRARY_PATH}

# Copy requirements file
COPY requirements-docker.txt ${LAMBDA_TASK_ROOT}/

# Install Python dependencies
# Use --no-cache-dir to reduce image size
RUN pip install --no-cache-dir -r ${LAMBDA_TASK_ROOT}/requirements-docker.txt

# Copy function code
COPY jobs/ ${LAMBDA_TASK_ROOT}/jobs/
COPY libs/ ${LAMBDA_TASK_ROOT}/libs/

# Set the CMD to your handler
CMD ["jobs.process_walk_graph.lambda_handler"]
