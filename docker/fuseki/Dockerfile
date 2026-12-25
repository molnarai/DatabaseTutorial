# Apache Jena Fuseki plus the Jena command line tools (arq, riot, shacl, tdb2.*).
FROM eclipse-temurin:21-jre
ARG JENA_VERSION=6.4.0
RUN set -eux; cd /opt; \
    for p in jena-fuseki jena; do \
      url="https://archive.apache.org/dist/jena/binaries/apache-$p-$JENA_VERSION.tar.gz"; \
      curl -fsSL "$url" -o $p.tgz; \
      echo "$(curl -fsSL "$url.sha512" | cut -d' ' -f1)  $p.tgz" | sha512sum -c -; \
      mkdir $p; tar -xzf $p.tgz -C $p --strip-components=1; rm $p.tgz; \
    done; \
    mkdir -p /fuseki
ENV FUSEKI_HOME=/opt/jena-fuseki FUSEKI_BASE=/fuseki JENA_HOME=/opt/jena JVM_ARGS=-Xmx1g
ENV PATH="/opt/jena/bin:/opt/jena-fuseki:/opt/jena-fuseki/bin:${PATH}"
COPY config.ttl /opt/config.ttl
WORKDIR /fuseki
EXPOSE 3030
CMD ["fuseki-server", "--config=/opt/config.ttl"]
