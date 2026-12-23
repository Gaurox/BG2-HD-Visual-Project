# WeiDU 251.00, locally built Windows AMD64 release

This mod distributes a local build of WeiDU under the GNU GPL version 2. See COPYING and the complete corresponding source tree in weidu-251.00/. The source and the Windows registry API correction are supplied for inspection and rebuilding.

- Upstream: https://github.com/WeiDUorg/weidu/releases/tag/v251.00
- Upstream commit: 5d94cb73661d74a6fd5126ede39c4c7b3748e188
- The included registry-api-correctness.patch records the local Windows API correction; it is already applied in the included source tree. The resource script contains the version fields produced by the upstream make target.
- Windows x64 environment: opam 2.6.1, OCaml 4.14.2+options with ocaml-option-default-unsafe-string and system-mingw, Cygwin/MinGW x64, make, Perl, and Elkhound 1.0.3 (as used in the upstream workflow). See weidu-251.00/README.md and .github/workflows/main.yaml for upstream build requirements.
- Build from the supplied source with the upstream make weidu target. The generated weidu.asm.exe is the x64 linker output. Prepare the release executable with the standard MinGW strip step, without executable compression. The uncompressed build was tested with both Baldur's Gate mods.
- SHA-256 of the supplied Windows executable: 204ea856ce4c830d0c67988f9ebaac1c5171c8c8c2715e999e05d638b326be3f
- The executable is unsigned and differs from the official packaged WeiDU release. The mod installer does not claim to be an official WeiDU release.

