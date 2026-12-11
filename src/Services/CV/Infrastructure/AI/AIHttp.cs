using SmartRecruitment.Application.Common;

namespace SmartRecruitment.Infrastructure.AI
{
    // Shared plumbing for calls to the Python AI service: turns every failure mode into an AIServiceException.
    internal static class AIHttp
    {
        public static async Task<string> PostAsync(HttpClient client, string path, HttpContent content, string operation)
        {
            HttpResponseMessage response;
            try
            {
                response = await client.PostAsync(path, content);
            }
            catch (HttpRequestException ex)
            {
                throw new AIServiceException($"The AI service is unreachable ({operation}).", false, ex);
            }
            catch (TaskCanceledException ex)
            {
                throw new AIServiceException($"The AI service timed out ({operation}).", false, ex);
            }

            using (response)
            {
                var body = await response.Content.ReadAsStringAsync();
                if (response.IsSuccessStatusCode)
                    return body;

                var status = (int)response.StatusCode;
                if (status >= 400 && status < 500)
                    throw new AIServiceException($"The AI service rejected the request ({operation}): {Shorten(body)}", true);

                throw new AIServiceException($"The AI service failed ({operation}), HTTP status {status}.");
            }
        }

        private static string Shorten(string value)
        {
            return value.Length <= 200 ? value : value.Substring(0, 200);
        }
    }
}
