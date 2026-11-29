package com.iterforge.trailmate.search.service;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.bind.DefaultValue;

/**
 * The search settings. Python: {@code config.py: Settings} ({@code candidates}, {@code rerank}).
 *
 * <p>Spring fills this record from the {@code trailmate.search.*} properties. Thanks to
 * "relaxed binding" the environment variables {@code TRAILMATE_SEARCH_RERANK} and
 * {@code TRAILMATE_SEARCH_CANDIDATES} set them too, like pydantic-settings does.
 *
 * @param rerank     stage 2: re-score the candidates with the embedder's cross-encoder
 * @param candidates chunks fetched before keeping the best one per trail
 */
@ConfigurationProperties("trailmate.search")
public record SearchProperties(
		@DefaultValue("true") boolean rerank,
		@DefaultValue("15") int candidates) {
}
