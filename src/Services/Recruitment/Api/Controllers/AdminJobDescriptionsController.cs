using Microsoft.AspNetCore.Mvc;
using SmartRecruitment.API.Models;
using SmartRecruitment.Application.UseCases.JobDescription.ApproveJobDescription;
using SmartRecruitment.Application.UseCases.JobDescription.RejectJobDescription;
using SmartRecruitment.Application.UseCases.JobDescription.StartJobDescriptionReview;

namespace SmartRecruitment.API.Controllers
{
    // Admin-only moderation endpoints, meant to be called by the Admin Service. NOT routed by the API Gateway.
    // Protected by the X-Admin-Key header (see Program.cs).
    [ApiController]
    [Route("internal/admin/job-descriptions")]
    public class AdminJobDescriptionsController : ControllerBase
    {
        private readonly StartJobDescriptionReviewHandler _startReviewHandler;
        private readonly ApproveJobDescriptionHandler _approveHandler;
        private readonly RejectJobDescriptionHandler _rejectHandler;

        public AdminJobDescriptionsController(
            StartJobDescriptionReviewHandler startReviewHandler,
            ApproveJobDescriptionHandler approveHandler,
            RejectJobDescriptionHandler rejectHandler)
        {
            this._startReviewHandler = startReviewHandler;
            this._approveHandler = approveHandler;
            this._rejectHandler = rejectHandler;
        }

        [HttpPatch("{id}/start-review")]
        public async Task<IActionResult> StartReview(Guid id)
        {
            try
            {
                await this._startReviewHandler.HandleAsync(new StartJobDescriptionReviewCommand(id));
                return this.NoContent();
            }
            catch (KeyNotFoundException ex)
            {
                return this.NotFound(new { message = ex.Message });
            }
            catch (InvalidOperationException ex)
            {
                return this.Conflict(new { message = ex.Message });
            }
        }

        [HttpPatch("{id}/approve")]
        public async Task<IActionResult> Approve(Guid id)
        {
            try
            {
                await this._approveHandler.HandleAsync(new ApproveJobDescriptionCommand(id));
                return this.NoContent();
            }
            catch (KeyNotFoundException ex)
            {
                return this.NotFound(new { message = ex.Message });
            }
            catch (InvalidOperationException ex)
            {
                return this.Conflict(new { message = ex.Message });
            }
        }

        [HttpPatch("{id}/reject")]
        public async Task<IActionResult> Reject(Guid id, [FromBody] RejectJobDescriptionRequest request)
        {
            try
            {
                await this._rejectHandler.HandleAsync(new RejectJobDescriptionCommand(id, request.Reason));
                return this.NoContent();
            }
            catch (KeyNotFoundException ex)
            {
                return this.NotFound(new { message = ex.Message });
            }
            catch (InvalidOperationException ex)
            {
                return this.Conflict(new { message = ex.Message });
            }
        }
    }
}
