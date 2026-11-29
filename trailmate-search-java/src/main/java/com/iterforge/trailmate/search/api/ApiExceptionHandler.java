package com.iterforge.trailmate.search.api;

import java.util.List;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestControllerAdvice;

/**
 * Turns invalid request bodies into HTTP 422, like FastAPI.
 *
 * <p>Spring's default for a failed {@code @Valid} or unreadable JSON is 400 Bad Request.
 * FastAPI (and so the Python service, and the contract) answers 422 Unprocessable Content.
 * A {@code @RestControllerAdvice} applies to every controller, so these handlers change it.
 * The body loosely follows FastAPI's shape: {@code {"detail": [{"loc": [...], "msg": "..."}]}}.
 */
@RestControllerAdvice
public class ApiExceptionHandler {

	/** A rule on {@link SearchRequest} failed, e.g. an empty query or k = 11. */
	@ExceptionHandler(MethodArgumentNotValidException.class)
	@ResponseStatus(HttpStatus.UNPROCESSABLE_CONTENT)
	public Map<String, Object> invalidField(MethodArgumentNotValidException e) {
		List<Map<String, Object>> errors = e.getBindingResult().getFieldErrors().stream()
				.map(error -> Map.<String, Object>of(
						"loc", List.of("body", error.getField()),
						"msg", String.valueOf(error.getDefaultMessage())))
				.toList();
		return Map.of("detail", errors);
	}

	/** The body is not JSON, or a field has the wrong type (e.g. {@code "k": "three"}). */
	@ExceptionHandler(HttpMessageNotReadableException.class)
	@ResponseStatus(HttpStatus.UNPROCESSABLE_CONTENT)
	public Map<String, Object> unreadableBody(HttpMessageNotReadableException e) {
		return Map.of("detail", List.of(Map.of("loc", List.of("body"), "msg", "invalid JSON body")));
	}
}
