using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.Filters;
using SmartRecruitment.Application.Common;

namespace SmartRecruitment.API.Filters
{
    // Translates Python AI service failures into proper HTTP responses instead of a generic 500:
    // 400 when the AI service rejected the input, 502 when it is down, too slow, or returned garbage.
    public class AIServiceExceptionFilter : IExceptionFilter
    {
        private readonly ILogger<AIServiceExceptionFilter> _logger;

        public AIServiceExceptionFilter(ILogger<AIServiceExceptionFilter> logger)
        {
            this._logger = logger;
        }

        public void OnException(ExceptionContext context)
        {
            if (context.Exception is not AIServiceException ex)
                return;

            this._logger.LogWarning(ex, "AI service call failed");

            var statusCode = ex.IsRejection
                ? StatusCodes.Status400BadRequest
                : StatusCodes.Status502BadGateway;

            context.Result = new ObjectResult(new { message = ex.Message }) { StatusCode = statusCode };
            context.ExceptionHandled = true;
        }
    }
}
