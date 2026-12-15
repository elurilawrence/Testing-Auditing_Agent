# Third-party components

License texts shipped with the original distributions and package `.dist-info/licenses` directories are retained. This is a component inventory, not a replacement for those terms. Check exact licenses, notices, source availability and redistribution obligations before public distribution.

| Component | License / provenance |
|---|---|
| CPython 3.12.10 Windows embeddable | PSF license and bundled notices; https://www.python.org/downloads/release/python-31210/ |
| PySide6 / Shiboken / Qt 6.12.1 | Community LGPLv3/GPLv3 and component-specific terms; https://doc.qt.io/qtforpython-6/licenses.html |
| Playwright Python 1.66.0 | Apache-2.0; Microsoft; wheel contains its driver and notices |
| Chrome for Testing 160.0.8195.19 | Google distribution and third-party browser component licenses; https://googlechromelabs.github.io/chrome-for-testing/ |
| ZAP 2.17.1 | Apache-2.0 core; retained passive add-ons retain their notices; https://github.com/zaproxy/zaproxy |
| Eclipse Temurin JRE 17 | GPL-2.0 with Classpath Exception and bundled notices; https://adoptium.net/ |
| Gitleaks 8.30.1 | MIT; https://github.com/gitleaks/gitleaks |
| Bandit 1.8.6 | Apache-2.0; https://github.com/PyCQA/bandit |
| axe-core 4.10.3 | MPL-2.0; Deque; full license in tools/AXE_LICENSE.txt |
| llama.cpp b13171 CPU Windows | MIT and bundled dependencies; https://github.com/ggml-org/llama.cpp |
| Qwen2.5-Coder-0.5B-Instruct GGUF Q4_K_M | Apache-2.0; Qwen; original model card/license retained in licenses/ |
| Pytest | MIT; see bundled package metadata |
| Hypothesis | MPL-2.0; see bundled package metadata |
| Schemathesis | MIT; see bundled package metadata |
| python-docx | MIT; see bundled package metadata |
| ReportLab open-source toolkit | BSD; see bundled package metadata |
| Pillow, lxml, psutil, PyYAML, JSON Schema and transitive packages | See exact wheel metadata, notices and BUILD_MANIFEST.json |
| Go launcher toolchain/standard library | BSD-style; Go license/authors/contributors retained in licenses/ |

Qt is dynamically loaded from replaceable library files in the extracted application folder. Source for corresponding open-source Qt/PySide releases is available through the Qt source archives and pyside-setup repository: https://download.qt.io/archive/ and https://code.qt.io/cgit/pyside/pyside-setup.git/ . Modified Qt library source is not included because the app uses upstream binaries. Any redistribution must satisfy the applicable LGPL/GPL requirements for the actual bundled modules and distribution method; this inventory does not certify compliance.

No Semgrep-maintained rule packs, proprietary scanners, paid model endpoints or paid testing subscriptions are included. Public OSV advisory lookups use https://api.osv.dev/ and do not transmit project source code.


Document adapters added in source edition 1.6: pypdf 6.21.4 (BSD-3-Clause) and striprtf 0.0.29 (BSD-3-Clause). They are installed via requirements, not embedded in this source ZIP. Their installed distribution includes the applicable license files. Office XML is read using lxml with external entities/network access disabled; document macros and uploaded scripts are not run.

Advanced adapters in 1.7 download optional tools separately; the source ZIP contains no third-party native scanner or Node binaries. Pinned releases and SHA256 receipts are in resources/advanced-tools.json. Opengrep is LGPL-2.1 licensed; preserve its notices and review its distribution/source obligations before distributing a compiled product. Nuclei, Katana, ffuf, Locust, Node.js and pngjs use their upstream licenses; Retire.js, Lighthouse and Puppeteer use Apache-2.0; pixelmatch uses ISC. The npm lockfile records all transitive modules and integrity values; their installed license files must accompany a redistributed bundle. No Nmap binary is included. This source release does not claim legal clearance for an arbitrary proprietary EXE bundle.
