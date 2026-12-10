# authorization-service-public-info

The interface library for the `authorization_service_public_info` relation: `authorization-service`'s
charm publishes its HTTP and gRPC addresses (`service_url` and `grpc_url`), and downstream charms
(such as `tenant-service` and `hook-service`) read them.

It is a Python package that lives in this repository and is not published on Charmhub or PyPI.
A charm that needs it adds it to its dependencies at a commit of this repository:

```
authorization-service-public-info @ git+https://github.com/canonical/authorization-service-operator@<commit>#subdirectory=interfaces/authorization_service_public_info
```

and adds `git` to the `build-packages` of its charm part in `charmcraft.yaml`. Requirer charms must
set `limit: 1` on the `authorization-service-public-info` relation endpoint in `charmcraft.yaml`.
Usage is in the module's docstring (`src/authorization_service_public_info/__init__.py`).
