using System.Net.Http.Headers;
using SmartRecruitment.Application.Interfaces;

namespace SmartRecruitment.Infrastructure.AI
{
    // Calls the Python FastAPI AI service (POST extract-text) to turn an uploaded PDF/DOCX into plain text.
    public class HttpCVTextExtractor : ICVTextExtractor
    {
        private readonly HttpClient _httpClient;

        public HttpCVTextExtractor(HttpClient httpClient)
        {
            this._httpClient = httpClient;
        }

        public async Task<string> ExtractTextAsync(byte[] fileContent, string fileName)
        {
            using var form = new MultipartFormDataContent();

            var filePart = new ByteArrayContent(fileContent);
            filePart.Headers.ContentType = new MediaTypeHeaderValue(GuessContentType(fileName));
            form.Add(filePart, "file", Path.GetFileName(fileName));

            var body = await AIHttp.PostAsync(this._httpClient, "extract-text", form, "text extraction");
            return AIResponseParser.ReadText(body);
        }

        private static string GuessContentType(string fileName)
        {
            return Path.GetExtension(fileName).ToLowerInvariant() switch
            {
                ".pdf" => "application/pdf",
                ".docx" => "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                _ => "application/octet-stream"
            };
        }
    }
}
