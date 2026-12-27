FROM alpine:3.22 AS build
RUN apk add --no-cache cmake curl-dev g++ make nlohmann-json openssl-dev
COPY . /uploader
RUN cmake -S /uploader -B /build && cmake --build /build -j && ctest --test-dir /build --output-on-failure

FROM alpine:3.22
RUN apk add --no-cache ca-certificates libcurl libstdc++
COPY --from=build /build/reprise-uploader /usr/local/bin/
ENTRYPOINT ["reprise-uploader"]
