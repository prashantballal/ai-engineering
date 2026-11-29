package com.iterforge.trailmate.search.requestid;

import feign.RequestInterceptor;
import feign.RequestTemplate;
import org.slf4j.MDC;
import org.springframework.stereotype.Component;

/**
 * Passes the current request id on to the embedder, as an {@code X-Request-ID} header.
 *
 * <p>Feign calls every {@link RequestInterceptor} bean before it sends a request. Feign calls
 * are blocking and run on the same thread as the incoming request, so the id that
 * {@link RequestIdFilter} put in the MDC is still there.
 */
@Component
public class RequestIdForwarder implements RequestInterceptor {

	@Override
	public void apply(RequestTemplate template) {
		String id = MDC.get(RequestIdFilter.MDC_KEY);
		if (id != null) {
			template.header(RequestIdFilter.HEADER, id);
		}
	}
}
