# Stockfish 18

The Linux container uses the unmodified official generic x86-64 release, compatible with SSE2 CPUs without requiring AVX2 or BMI2.

- Binary archive is [stockfish-ubuntu-x86-64.tar](https://github.com/official-stockfish/Stockfish/releases/download/sf_18/stockfish-ubuntu-x86-64.tar).
- Archive SHA-256 is `5c6f38b02a4da5f3ffe763f27da6c3e743eebefd92b50cb3661623b96696adff`. The Docker build verifies this before extraction.
- Corresponding source revision is [cb3d4ee9b47d0c5aae855b12379378ea1439675c](https://github.com/official-stockfish/Stockfish/tree/cb3d4ee9b47d0c5aae855b12379378ea1439675c).
- The source archive is [available at that exact revision](https://github.com/official-stockfish/Stockfish/archive/cb3d4ee9b47d0c5aae855b12379378ea1439675c.tar.gz). Source and build instructions also accompany the official binary archive.
- The complete GPL version 3 text is included in [COPYING](COPYING).

The container includes this notice and the license under `/app/third_party/stockfish`. Retain them and the corresponding-source links when sharing the image. No Stockfish modifications are made.

The existing ignored Windows executable remains a local development asset. Its original download provenance has not been established, so it is excluded from the container and Git. To use a known official Windows build, download Stockfish 18 from the same official release, extract it outside Git, and set `STOCKFISH_PATH` to that executable.
