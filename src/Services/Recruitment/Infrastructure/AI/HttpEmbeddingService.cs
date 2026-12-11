using System.Text;
using System.Text.Json;
using SmartRecruitment.Application.Interfaces;

namespace SmartRecruitment.Infrastructure.AI
{
    // Calls the Python FastAPI AI service (POST generate-embedding), which runs sentence-transformers
    // all-MiniLM-L6-v2 and returns a 384-dimension vector.
    public class HttpEmbeddingService : IEmbeddingService
    {
        public const int ExpectedDimensions = 384;

        private readonly HttpClient _httpClient;

        public HttpEmbeddingService(HttpClient httpClient)
        {
            this._httpClient = httpClient;
        }

        public async Task<float[]> GenerateEmbeddingAsync(string text)
        {
            if (string.IsNullOrWhiteSpace(text))
                throw new InvalidOperationException("Cannot generate an embedding for empty text.");

            var payload = JsonSerializer.Serialize(new { text });
            using var content = new StringContent(payload, Encoding.UTF8, "application/json");

            var body = await AIHttp.PostAsync(this._httpClient, "generate-embedding", content, "embedding generation");
            return AIResponseParser.ReadEmbedding(body, ExpectedDimensions);
        }
    }
}
