using Microsoft.AspNetCore.Mvc;
using SmartRecruitment.API.Models;
using SmartRecruitment.Application.UseCases.Company.ApproveCompany;
using SmartRecruitment.Application.UseCases.Company.RejectCompany;

namespace SmartRecruitment.API.Controllers
{
    // Admin-only endpoints, meant to be called by the Admin Service. NOT routed by the API Gateway.
    // Protected by the X-Admin-Key header (see Program.cs).
    [ApiController]
    [Route("internal/admin/companies")]
    public class AdminCompaniesController : ControllerBase
    {
        private readonly ApproveCompanyHandler _approveCompanyHandler;
        private readonly RejectCompanyHandler _rejectCompanyHandler;

        public AdminCompaniesController(
            ApproveCompanyHandler approveCompanyHandler,
            RejectCompanyHandler rejectCompanyHandler)
        {
            this._approveCompanyHandler = approveCompanyHandler;
            this._rejectCompanyHandler = rejectCompanyHandler;
        }

        [HttpPatch("{id}/approve")]
        public async Task<IActionResult> Approve(Guid id)
        {
            try
            {
                var command = new ApproveCompanyCommand(id);
                await this._approveCompanyHandler.HandleAsync(command);

                return this.NoContent();
            }
            catch (KeyNotFoundException ex)
            {
                return this.NotFound(new { message = ex.Message });
            }
            catch (InvalidOperationException ex)
            {
                // e.g. company is not in Pending status
                return this.Conflict(new { message = ex.Message });
            }
        }

        [HttpPatch("{id}/reject")]
        public async Task<IActionResult> Reject(Guid id, [FromBody] RejectCompanyRequest request)
        {
            try
            {
                var command = new RejectCompanyCommand(id, request.Reason);
                await this._rejectCompanyHandler.HandleAsync(command);

                return this.NoContent();
            }
            catch (KeyNotFoundException ex)
            {
                return this.NotFound(new { message = ex.Message });
            }
            catch (InvalidOperationException ex)
            {
                // e.g. company is not Pending, or reason is empty
                return this.Conflict(new { message = ex.Message });
            }
        }
    }
}
