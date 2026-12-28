#!/bin/bash
# build_image.sh <PrimePCB clone>     builds primepcb:u, the PrimePCB verifier environment, on Ubuntu 25.10.
# PrimePCB's own image is debian:trixie-slim. deb.debian.org is not reachable from the cloud container; Ubuntu 25.10
# carries close versions (KiCad 9.0.3, ngspice 44.2, FreeCAD 1.0.0). The task's files are mounted at run time (verify.sh).
# HTTPS_PROXY and CA (a CA bundle file) are used when set.
set -e; P=${1:?PrimePCB clone}; W=$(mktemp -d); cp "${CA:-/etc/ssl/certs/ca-certificates.crt}" $W/ca.crt
{ echo 'FROM ubuntu:25.10'; echo 'ENV DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8 LC_ALL=C.UTF-8'; echo 'COPY ca.crt /etc/ca-proxy.crt'
  echo "RUN printf 'Acquire::https::CAInfo \"/etc/ca-proxy.crt\";\\n${HTTPS_PROXY:+Acquire::https::Proxy \"$HTTPS_PROXY\";\\n}' > /etc/apt/apt.conf.d/99p && sed -i 's|http://|https://|' /etc/apt/sources.list.d/*.sources"
  sed -n '/^RUN apt-get/,$p' $P/tasks/0001/tests/Dockerfile | grep -v '^COPY \. /tests'; } > $W/Dockerfile
docker build --network host -t primepcb:u $W
