using System.Security.Cryptography;
using System.Text;
using Microsoft.EntityFrameworkCore;
using SmartRecruitment.Application.Interfaces;
using SmartRecruitment.Application.UseCases.Interview.CancelInterview;
using SmartRecruitment.Application.UseCases.Interview.MarkInterviewCompleted;
using SmartRecruitment.Application.UseCases.Interview.RecordInterviewResult;
using SmartRecruitment.Application.UseCases.Interview.ScheduleInterview;
using SmartRecruitment.Application.UseCases.JobDescription.ApproveJobDescription;
using SmartRecruitment.Application.UseCases.JobDescription.PublishJobDescription;
using SmartRecruitment.Application.UseCases.JobDescription.RejectJobDescription;
using SmartRecruitment.Application.UseCases.JobDescription.StartJobDescriptionReview;
using SmartRecruitment.Application.UseCases.JobDescription.SubmitJobDescription;
using SmartRecruitment.Application.UseCases.Matching.MatchCandidatesForJobDescription;
using SmartRecruitment.Infrastructure.AI;
using SmartRecruitment.Infrastructure.Gateways;
using SmartRecruitment.Infrastructure.Persistence;
using SmartRecruitment.Infrastructure.Persistence.Repositories;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers(options =>
    options.Filters.Add<SmartRecruitment.API.Filters.AIServiceExceptionFilter>());
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();

builder.Services.AddDbContext<RecruitmentDbContext>(options =>
    options.UseNpgsql(builder.Configuration.GetConnectionString("DefaultConnection")));

builder.Services.AddScoped<IJobDescriptionRepository, JobDescriptionRepository>();
builder.Services.AddScoped<IInterviewRepository, InterviewRepository>();

// Fail fast at startup instead of on the first request that needs the AI service
var aiServiceUrl = builder.Configuration["AIService:BaseUrl"]
    ?? throw new InvalidOperationException("Missing configuration value AIService:BaseUrl");

// Adapter calling the Python AI Service (embeddings for job descriptions)
builder.Services.AddHttpClient<IEmbeddingService, HttpEmbeddingService>(client =>
    ConfigureAIClient(client, aiServiceUrl, 30));

// HTTP gateways to the services that own Candidate, Company and CV data
builder.Services.AddHttpClient<ICandidateGateway, CandidateHttpGateway>(client =>
    ConfigureInternalClient(client, builder.Configuration, "Candidate"));
builder.Services.AddHttpClient<ICompanyGateway, CompanyHttpGateway>(client =>
    ConfigureInternalClient(client, builder.Configuration, "Company"));
builder.Services.AddHttpClient<ICVGateway, CVHttpGateway>(client =>
    ConfigureInternalClient(client, builder.Configuration, "CV"));

builder.Services.AddScoped<SubmitJobDescriptionHandler>();
builder.Services.AddScoped<StartJobDescriptionReviewHandler>();
builder.Services.AddScoped<ApproveJobDescriptionHandler>();
builder.Services.AddScoped<RejectJobDescriptionHandler>();
builder.Services.AddScoped<PublishJobDescriptionHandler>();

builder.Services.AddScoped<ScheduleInterviewHandler>();
builder.Services.AddScoped<MarkInterviewCompletedHandler>();
builder.Services.AddScoped<RecordInterviewResultHandler>();
builder.Services.AddScoped<CancelInterviewHandler>();

builder.Services.AddScoped<MatchCandidatesForJobDescriptionHandler>();

static void ConfigureAIClient(HttpClient client, string baseUrl, int timeoutSeconds)
{
    // Base address must end with '/' so relative paths like "extract-text" are appended correctly
    client.BaseAddress = new Uri(baseUrl.TrimEnd('/') + "/");
    client.Timeout = TimeSpan.FromSeconds(timeoutSeconds);
}

static void ConfigureInternalClient(HttpClient client, IConfiguration configuration, string serviceName)
{
    // Base address must end with '/' so relative paths like "internal/..." are appended correctly
    client.BaseAddress = new Uri(configuration[$"Services:{serviceName}"]
        ?? throw new InvalidOperationException($"Missing configuration value Services:{serviceName}"));
    client.Timeout = TimeSpan.FromSeconds(15);

    var internalKey = configuration["InternalApiKey"];
    if (!string.IsNullOrEmpty(internalKey))
        client.DefaultRequestHeaders.Add("X-Internal-Key", internalKey);
}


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
