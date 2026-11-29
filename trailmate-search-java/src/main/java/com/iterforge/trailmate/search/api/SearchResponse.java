package com.iterforge.trailmate.search.api;

import java.util.List;

/**
 * The body returned by {@code POST /search}. Python: {@code models.py: SearchResponse}.
 * {@code tookMs} is written as {@code took_ms} (see {@link TrailResult} for why).
 */
public record SearchResponse(String query, List<TrailResult> results, double tookMs) {
}
