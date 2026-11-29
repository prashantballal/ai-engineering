package com.iterforge.trailmate.search.requestid;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.UUID;
import java.util.regex.Pattern;
import org.slf4j.MDC;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

/**
 * Gives every request an id, so log lines from this service and the embedder can be matched up.
 *
 * <p>A servlet filter wraps every request, like a FastAPI middleware. It:
 * <ol>
 *   <li>takes the caller's {@code X-Request-ID} header, or makes a new id (a UUID as 32 hex chars);</li>
 *   <li>puts it in the SLF4J MDC under {@code request_id}, so every log line on this thread
 *       shows it (see {@code logging.pattern.console});</li>
 *   <li>echoes it in the response header;</li>
 *   <li>removes it from the MDC afterwards. Server threads are reused, so a leftover id would
 *       leak into the next request's logs.</li>
 * </ol>
 * An incoming id that doesn't look like an id (too long, odd characters) is replaced, so
 * callers can't write arbitrary text into our logs.
 */
@Component
@Order(Ordered.HIGHEST_PRECEDENCE) // run first, so everything after it is logged with the id
public class RequestIdFilter extends OncePerRequestFilter {

	public static final String HEADER = "X-Request-ID";
	public static final String MDC_KEY = "request_id";
	private static final Pattern SAFE_ID = Pattern.compile("[A-Za-z0-9._-]{1,64}");

	@Override
	protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response,
			FilterChain chain) throws ServletException, IOException {
		String id = request.getHeader(HEADER);
		if (id == null || !SAFE_ID.matcher(id).matches()) {
			id = UUID.randomUUID().toString().replace("-", ""); // like Python's uuid4().hex
		}
		MDC.put(MDC_KEY, id);
		response.setHeader(HEADER, id);
		try {
			chain.doFilter(request, response); // the rest of the request: controller, service, ...
		}
		finally {
			MDC.remove(MDC_KEY);
		}
	}
}
