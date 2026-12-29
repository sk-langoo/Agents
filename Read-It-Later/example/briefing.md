# Reading brief

2 distinct sources · 2 projects

## Supplier reliability

Which signals should trigger a planner review before a delivery slips?

Shared topic **supplier** — S1, S2

### S1 · delivery window, lead time, supplier

> The pilot team tracked lead time separately for each supplier.

> A late dispatch notice arrived two days before the delivery window closed.

### S2 · supplier

> A supplier delay can consume the buffer reserved for maintenance.

> Planners tested a shorter production run to preserve the next downtime window.

## Factory capacity

How much recovery time should we leave in the production plan?

### S2 · buffer, downtime, maintenance

> A supplier delay can consume the buffer reserved for maintenance.

> Planners tested a shorter production run to preserve the next downtime window.

## Research coverage map

```json
{
  "projects": {
    "Supplier reliability": {
      "sources": {
        "S1": [
          "delivery window",
          "lead time",
          "supplier"
        ],
        "S2": [
          "supplier"
        ]
      },
      "uncovered": []
    },
    "Factory capacity": {
      "sources": {
        "S2": [
          "buffer",
          "downtime",
          "maintenance"
        ]
      },
      "uncovered": []
    }
  },
  "cross_project_sources": {
    "S2": [
      "Supplier reliability",
      "Factory capacity"
    ]
  },
  "note": "Keyword coverage is a research lead. Check excerpts for relevance."
}
```

## Source index

**S1** field-notes.txt

**S2** operations.html
