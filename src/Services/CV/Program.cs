using System.Security.Cryptography;
using System.Text;
using Microsoft.EntityFrameworkCore;
using SmartRecruitment.Application.Interfaces;
using SmartRecruitment.Application.UseCases.CV.FinalizeCV;
using SmartRecruitment.Application.UseCases.CV.GetFinalizedCVEmbeddings;
using SmartRecruitment.Application.UseCases.CV.UpdateCVContent;
using SmartRecruitment.Application.UseCases.CV.UploadCV;
using SmartRecruitment.Infrastructure.AI;
using SmartRecruitment.Infrastructure.Persistence;
using SmartRecruitment.Infrastructure.Persistence.Repositories;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers(options =>
    options.Filters.Add<SmartRecruitment.API.Filters.AIServiceExceptionFilter>());
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();

builder.Services.AddDbContext<CVDbContext>(options =>
    options.UseNpgsql(builder.Configuration.GetConnectionString("DefaultConnection")));

builder.Services.AddScoped<ICVRepository, CVRepository>();

// Fail fast at startup instead of on the first request that needs the AI service
var aiServiceUrl = builder.Configuration["AIService:BaseUrl"]
    ?? throw new InvalidOperationException("Missing configuration value AIService:BaseUrl");

// Adapters calling the Python AI Service (text extraction + embeddings)
builder.Services.AddHttpClient<IEmbeddingService, HttpEmbeddingService>(client =>
    ConfigureAIClient(client, aiServiceUrl, 60));
builder.Services.AddHttpClient<ICVTextExtractor, HttpCVTextExtractor>(client =>
    ConfigureAIClient(client, aiServiceUrl, 60));

builder.Services.AddScoped<UploadCVHandler>();
builder.Services.AddScoped<UpdateCVContentHandler>();
builder.Services.AddScoped<FinalizeCVHandler>();
builder.Services.AddScoped<GetFinalizedCVEmbeddingsHandler>();

static void ConfigureAIClient(HttpClient client, string baseUrl, int timeoutSeconds)
{
    // Base address must end with '/' so relative paths like "extract-text" are appended correctly
    client.BaseAddress = new Uri(baseUrl.TrimEnd('/') + "/");
    client.Timeout = TimeSpan.FromSeconds(timeoutSeconds);
}

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

// Internal endpoints (/internal/*) are only meant for other services, never for the public.
// Fail-closed: outside Development the key is mandatory and the service refuses to start without it.
var internalKey = app.Configuration["InternalApiKey"];
if (string.IsNullOrWhiteSpace(internalKey) && !app.Environment.IsDevelopment())
    throw new InvalidOperationException("InternalApiKey must be configured outside the Development environment.");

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
    if (context.Request.Path.StartsWithSegments("/internal")
        && !IsKeyAccepted(internalKey, context.Request.Headers["X-Internal-Key"].ToString(), app.Environment.IsDevelopment()))
    {
        context.Response.StatusCode = StatusCodes.Status403Forbidden;
        return;
    }

    await next();
});

app.MapGet("/health", () => Results.Ok(new { status = "ok" }));
app.MapControllers();

app.Run();
