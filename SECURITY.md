# Security Policy

ReelForge runs entirely on your machine: no accounts, no telemetry, no
uploads. The main risks are the usual ones for a tool that shells out
to FFmpeg — untrusted media files and paths.

- Media paths are passed to FFmpeg as argument lists, never through a
  shell string.
- Caption file paths embedded in filter graphs are escaped.
- The PowerShell setup script only installs software when you pass
  `-Install` explicitly.

If you find a vulnerability, please open a GitHub issue with the label
`security` or contact the maintainer through the repository. Do not
include personal media or credentials in reports.
