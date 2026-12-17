# Architecture

```text
React + TypeScript + React Flow
              |
          REST / JSON
              |
          FastAPI API
              |
   Repository scanner (safe root)
              |
        Python AST parser
              |
      Internal import resolver
              |
        NetworkX DiGraph
              |
     Metrics + impact analysis
```

The analysis pipeline is deterministic. Source files are parsed as syntax trees; they are never imported or executed. Import resolution is intentionally conservative. Graph edges currently represent resolved internal module imports.
