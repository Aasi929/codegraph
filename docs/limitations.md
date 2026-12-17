# Limitations and interpretation

- Only Python source files are analysed in this release.
- Dynamic imports, runtime monkey-patching, reflection, and dynamic dispatch are not fully resolved.
- The call extractor records syntactic call expressions but does not yet resolve every call to a definition.
- Circular dependency groups are strongly connected components in the module import graph.
- Change impact means graph reachability through reverse dependency edges; it is not a defect probability.
- Analysis is in memory and is replaced by the next analysis run.
- The local API should not be exposed to untrusted networks.
