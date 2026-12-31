# Security scan results

The [machine-readable scan record](scans.json) contains the local dependency, working-tree secret, Git history secret, and application image results. The history scan on the initial local submission caught synthetic access tokens in k6 setup data. The exporter now writes only metrics and timing state. The recorded run was sanitized before the final local commit. Gitleaks scans use redacted output.

The initial dependency audit reported advisories in the base image's bundled `pip` 25.0.1. Upgrading the build-time installer to 26.3.1 cleared the dependency audit. A subsequent Trivy scan detected the vulnerable bundled `setuptools` component in the Python installation tooling. The final runtime image removes its installer and `ensurepip` bundle after dependencies are installed. [Setuptools advisory](https://github.com/pypa/setuptools/security/advisories/GHSA-5rjg-fvgr-3xxf)

The final dependency audit found no known advisories across 54 installed runtime packages. Trivy found no fixable high or critical findings in the application image. It recorded 53 high, 87 medium, 71 low, and 38 unknown-severity findings in total. High findings without a fix remain open for review.

CI reports image findings by severity and blocks fixable high or critical findings. The configured gates also block dependency advisories and credential findings. A passing local gate applies to the scanned image and advisory database snapshot.
