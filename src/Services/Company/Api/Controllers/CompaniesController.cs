using Microsoft.AspNetCore.Mvc;
using SmartRecruitment.API.Models;
using SmartRecruitment.Application.UseCases.Company.RegisterCompany;

namespace SmartRecruitment.API.Controllers
{
    [ApiController]
    [Route("api/companies")]
    public class CompaniesController : ControllerBase
    {
        private readonly RegisterCompanyHandler _registerCompanyHandler;

        public CompaniesController(RegisterCompanyHandler registerCompanyHandler)
        {
            this._registerCompanyHandler = registerCompanyHandler;
        }

        [HttpPost]
        public async Task<IActionResult> Register([FromBody] RegisterCompanyRequest request)
        {
            try
            {
                var command = new RegisterCompanyCommand(request.Name, request.Email, request.BusinessRegistrationNumber);
                var companyId = await this._registerCompanyHandler.HandleAsync(command);

                return this.CreatedAtAction(nameof(Register), new { id = companyId }, new { id = companyId });
            }
            catch (InvalidOperationException ex)
            {
                // e.g. duplicate email
                return this.Conflict(new { message = ex.Message });
            }
        }
    }
}
