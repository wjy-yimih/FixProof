# FixProof

Check whether a Python fix has reached a stable release and whether your dependency limits allow it on the Python versions you use.

## Try it in chat

If the event preview looks blank, choose **New tab** and sign in to ASI:One. Try one message at a time.

- Can the judges install the fix in psf/requests#7328 on Python 3.9? Check Python 3.11 too.
- add constraint urllib3<1.20
- change urllib3<2
- requests==2.34.0 urllib3<2 on Python 3.11

Linux x86-64 is the default. Say "windows" for Windows x64, "macos" for Apple Silicon, or "linux" to switch back. You can change just the platform or constraint within a conversation.

## What you get

A side-by-side report with links to GitHub ancestry and PyPI metadata, dependency pins when uv solves the request, and POSIX shell commands to reproduce it. When a direct dependency cap conflicts, FixProof tries a separate run with a smaller change and reports whether it worked.

For an explicit pin such as `requests==2.32.0 Python 3.11 and 3.12`, a YANKED warning links to the withdrawal notice even if uv can resolve the pin. Range checks skip withdrawn versions.

## Limits and privacy

Use public GitHub links or public PyPI requirement lines. Do not send secrets, private package names or files. Results describe dependency resolution on the target platform. Source builds, actual installs, runtime behavior and backports require additional testing. A timeout returns `VERSION_ONLY_NOT_SOLVED`.

FixProof keeps short-lived conversation parameters in memory. Local metrics omit raw messages and addresses. When event counting is enabled, a project-specific pseudonym is sent to Merry Shipmas for each new nonempty text message.
