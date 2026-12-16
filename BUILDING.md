# Developer rebuild

<<<<<<< HEAD
This version 2.0.0 delivery is the VS Code source edition. Start it using README.md. These instructions are for developers creating a separate Windows EXE; the ZIP does not include an updated EXE.
=======
This version 1.7 delivery is the VS Code source edition. Start it using README.md. These instructions are for developers creating a separate Windows EXE; the ZIP does not include an updated EXE.
>>>>>>> origin/main

The earlier Windows x64 release was cross-built on Linux x64 using Python 3.12+, pip, packaging and the upstream Go toolchain. Its historical dependency build metadata is retained in BUILD_MANIFEST.json. The embedded Windows Python interpreter and Windows wheel packages are assembled without executing them on Linux. Update release version metadata and validate a new build before distribution.

1. On a Linux x64 development machine, install Python development tools and `packaging`.
2. From the source folder, run `python packaging/bootstrap_build.py`. This downloads Windows wheels, the Python embedded ZIP, compatible Chrome for Testing, ZAP, a Windows Java runtime, Gitleaks, llama.cpp and the model. Network access and several GB of disk space are required. Original release metadata in `vendor/*release.json` pins tool assets when present.
3. Run `python packaging/build_release.py`. The output is `release/AuditPilot.exe`, with checksums. The launcher source embeds `packaging/payload.zip` into the Go Windows GUI executable.
4. Validate the new artifact on a clean Windows machine, including OTP login to a disposable test application, PDF/Word rendering, passive scanner startup and local model inference. Cross-compilation is not a substitute for this acceptance test.

The Python dependencies and external assets are preserved as separate libraries/runtime components in the extracted application. `BUILD_MANIFEST.json` lists the exact selected wheels and hashes. Use an updated reviewed dependency lock and repeat compatibility/security evaluation before shipping a new version. The upstream browser package's `browsers.json` determines the Chrome for Testing version.

Source-run and serve commands are in README.md. Tests: `python -m pytest tests -q`. Browser fixtures use the managed browser, or AUDITPILOT_TEST_CHROMIUM. In restricted Linux environments AUDITPILOT_TEST_SINGLE_PROCESS=1 enables explicit test-only single-process arguments; the Windows UI does not enable those arguments.

The Windows EXE is unsigned. Production distribution needs a release/signing/update process and component-license compliance review. Toolchain and model binaries are omitted from the small source ZIP because they are fetched by the bootstrap.


For a build containing the advanced adapters, materialize the pinned Windows tool assets in resources/advanced-tools.json under tools/, install the frozen runtime/package-lock.json with lifecycle scripts disabled, and include runtime/node_modules plus the managed tools/node Windows runtime. On Windows setup_advanced.py performs this step. The Linux historical bootstrap alone does not provision those optional advanced components. The builder now copies the runtime JavaScript/Node package tree as well as web/resources into the extracted payload. A source ZIP contains these manifests/scripts but omits node_modules and native binaries. Verify the resulting EXE on Windows; this source update does not contain a newly built EXE.
<<<<<<< HEAD

The build requirements now include the source pins, optional desktop runtime and requirements-db.txt for SELECT-only MySQL verification. Configure credentials outside the payload. Validate actual Windows browser interaction and MySQL credentials before release.
=======
>>>>>>> origin/main
