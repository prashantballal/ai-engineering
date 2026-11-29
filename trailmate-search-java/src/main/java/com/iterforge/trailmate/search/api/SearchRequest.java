package com.iterforge.trailmate.search.api;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

/**
 * The body of {@code POST /search}. Python: {@code models.py: SearchRequest}.
 *
 * <p>A Java {@code record} is an immutable data class: the compiler writes the constructor,
 * the accessors ({@code query()}, {@code k()}), {@code equals}, {@code hashCode} and
 * {@code toString}. The annotations are Bean Validation rules, the Java version of pydantic's
 * {@code Field(min_length=1, max_length=500)} and {@code Field(ge=1, le=10)}. They are checked
 * when the controller parameter is marked {@code @Valid}.
 *
 * @param query what the user is looking for, 1 to 500 characters
 * @param k     how many distinct trails to return, 1 to 10 (default 3)
 */
public record SearchRequest(
		@NotNull @Size(min = 1, max = 500) String query,
		@Min(1) @Max(10) Integer k) {

	/** The "compact constructor" runs before the fields are set: here it fills in the default. */
	public SearchRequest {
		if (k == null) {
			k = 3; // pydantic: k: int = Field(default=3, ...)
		}
	}
}
