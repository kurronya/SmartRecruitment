using Microsoft.AspNetCore.Mvc;
using SmartRecruitment.API.Models;
using SmartRecruitment.Application.UseCases.JobDescription.PublishJobDescription;
using SmartRecruitment.Application.UseCases.JobDescription.SubmitJobDescription;

namespace SmartRecruitment.API.Controllers
{
    [ApiController]
    [Route("api/job-descriptions")]
    public class JobDescriptionsController : ControllerBase
    {
        private readonly SubmitJobDescriptionHandler _submitHandler;
        private readonly PublishJobDescriptionHandler _publishHandler;

        public JobDescriptionsController(
            SubmitJobDescriptionHandler submitHandler,
            PublishJobDescriptionHandler publishHandler)
        {
            this._submitHandler = submitHandler;
            this._publishHandler = publishHandler;
        }

        [HttpPost]
        public async Task<IActionResult> Submit([FromBody] SubmitJobDescriptionRequest request)
        {
            try
            {
                var command = new SubmitJobDescriptionCommand(
                    request.CompanyId, request.Title, request.Description, request.Requirements);
                var jobDescriptionId = await this._submitHandler.HandleAsync(command);

                return this.CreatedAtAction(nameof(Submit), new { id = jobDescriptionId }, new { id = jobDescriptionId });
            }
            catch (KeyNotFoundException ex)
            {
                return this.NotFound(new { message = ex.Message });
            }
            catch (InvalidOperationException ex)
            {
                // e.g. company is not verified yet
                return this.Conflict(new { message = ex.Message });
            }
        }

        [HttpPatch("{id}/publish")]
        public async Task<IActionResult> Publish(Guid id)
        {
            try
            {
                await this._publishHandler.HandleAsync(new PublishJobDescriptionCommand(id));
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
