# Docker CLI'yi resmi imajdan al (download.docker.com'a gerek kalmadan)
FROM docker:27-cli AS dockercli

FROM python:3.11-slim

# Botu yönetebilmek için sadece docker istemcisi
COPY --from=dockercli /usr/local/bin/docker /usr/local/bin/docker

WORKDIR /app
COPY requirements.txt .
# Bazı ağlar MITM proxy + özel CA kullanır; pip'in takılmaması için güvenilir host'lar.
# (Açık internette bu satırlardan PIP_TRUSTED_HOST kısmını kaldırabilirsiniz.)
RUN pip install --no-cache-dir \
        --trusted-host pypi.org \
        --trusted-host files.pythonhosted.org \
        --trusted-host pypi.python.org \
        -r requirements.txt

COPY app.py .
COPY templates ./templates

EXPOSE 5000
CMD ["python", "app.py"]
