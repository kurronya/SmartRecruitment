using System.Security.Cryptography;
using System.Text;
using Microsoft.EntityFrameworkCore;
using SmartRecruitment.Application.Interfaces;
using SmartRecruitment.Application.UseCases.Company.ApproveCompany;
using SmartRecruitment.Application.UseCases.Company.GetCompanyVerificationStatus;
using SmartRecruitment.Application.UseCases.Company.RegisterCompany;
using SmartRecruitment.Application.UseCases.Company.RejectCompany;
using SmartRecruitment.Infrastructure.Persistence;
using SmartRecruitment.Infrastructure.Persistence.Repositories;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();

builder.Services.AddDbContext<CompanyDbContext>(options =>
    options.UseNpgsql(builder.Configuration.GetConnectionString("DefaultConnection")));

builder.Services.AddScoped<ICompanyRepository, CompanyRepository>();

builder.Services.AddScoped<RegisterCompanyHandler>();
builder.Services.AddScoped<ApproveCompanyHandler>();
builder.Services.AddScoped<RejectCompanyHandler>();
builder.Services.AddScoped<GetCompanyVerificationStatusHandler>();

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

// Internal endpoints (/internal/*) are only meant for other services, never for the public.
// Fail-closed: outside Development the keys are mandatory and the service refuses to start without them.
var internalKey = app.Configuration["InternalApiKey"];
if (string.IsNullOrWhiteSpace(internalKey) && !app.Environment.IsDevelopment())
    throw new InvalidOperationException("InternalApiKey must be configured outside the Development environment.");

// Admin endpoints (/internal/admin/*) have their own key so the Admin Service can be told apart from the other services
var adminKey = app.Configuration["AdminApiKey"];
if (string.IsNullOrWhiteSpace(adminKey) && !app.Environment.IsDevelopment())
    throw new InvalidOperationException("AdminApiKey must be configured outside the Development environment.");

static bool IsKeyAccepted(string? expected, string? provided, bool isDevelopment)
{
    // Development without a configured key keeps working out of the box
    if (string.IsNullOrEmpty(expected))
        return isDevelopment;

    // Constant-time comparison so the key cannot be guessed from response timing
    return !string.IsNullOrEmpty(provided)
        && CryptographicOperations.FixedTimeEquals(
            Encoding.UTF8.GetBytes(expected), Encoding.UTF8.GetBytes(provided));
}

app.Use(async (context, next) =>
{
    var path = context.Request.Path;
    var isDevelopment = app.Environment.IsDevelopment();

    var allowed = path.StartsWithSegments("/internal/admin")
        ? IsKeyAccepted(adminKey, context.Request.Headers["X-Admin-Key"].ToString(), isDevelopment)
        : !path.StartsWithSegments("/internal")
            || IsKeyAccepted(internalKey, context.Request.Headers["X-Internal-Key"].ToString(), isDevelopment);

    if (!allowed)
    {
        context.Response.StatusCode = StatusCodes.Status403Forbidden;
        return;
    }

    await next();
});

app.MapGet("/health", () => Results.Ok(new { status = "ok" }));
app.MapControllers();

app.Run();
