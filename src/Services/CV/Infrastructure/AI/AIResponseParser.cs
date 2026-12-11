using System.Text.Json;
using SmartRecruitment.Application.Common;

namespace SmartRecruitment.Infrastructure.AI
{
    // Reads the JSON the Python AI service returns. The expected shapes are
    //   /extract-text        -> { "text": "..." }
    //   /generate-embedding  -> { "embedding": [ ...floats... ] }
    // Parsing is lenient about the property name (falls back to the first matching value)
    // but strict about the content, so a contract mismatch fails with a clear message.
    internal static class AIResponseParser
    {
        public static string ReadText(string json)
        {
            using var document = ParseJson(json);
            var root = document.RootElement;

            if (root.ValueKind == JsonValueKind.String)
                return root.GetString() ?? string.Empty;

            if (root.ValueKind == JsonValueKind.Object)
            {
                foreach (var property in root.EnumerateObject())
                {
                    if (property.Value.ValueKind == JsonValueKind.String
                        && string.Equals(property.Name, "text", StringComparison.OrdinalIgnoreCase))
                        return property.Value.GetString() ?? string.Empty;
                }

                foreach (var property in root.EnumerateObject())
                {
                    if (property.Value.ValueKind == JsonValueKind.String)
                        return property.Value.GetString() ?? string.Empty;
                }
            }

            throw new AIServiceException($"Unexpected response from the AI service (text extraction): {Describe(root)}");
        }

        public static float[] ReadEmbedding(string json, int expectedDimensions)
        {
            using var document = ParseJson(json);
            var array = FindNumberArray(document.RootElement);

            var embedding = new float[array.GetArrayLength()];
            var index = 0;
            foreach (var item in array.EnumerateArray())
            {
                if (item.ValueKind != JsonValueKind.Number)
                    throw new AIServiceException("Unexpected response from the AI service (embedding): the vector contains a non-number.");

                var value = item.GetSingle();
                if (float.IsNaN(value) || float.IsInfinity(value))
                    throw new AIServiceException("Unexpected response from the AI service (embedding): the vector contains an invalid number.");

                embedding[index++] = value;
            }

            if (embedding.Length != expectedDimensions)
                throw new AIServiceException(
                    $"Unexpected response from the AI service (embedding): expected {expectedDimensions} dimensions but received {embedding.Length}.");

            return embedding;
        }

        private static JsonElement FindNumberArray(JsonElement root)
        {
            var candidate = root;

            if (root.ValueKind == JsonValueKind.Object)
            {
                var found = false;
                foreach (var property in root.EnumerateObject())
                {
                    if (property.Value.ValueKind == JsonValueKind.Array
                        && string.Equals(property.Name, "embedding", StringComparison.OrdinalIgnoreCase))
                    {
                        candidate = property.Value;
                        found = true;
                        break;
                    }
                }

                if (!found)
                {
                    foreach (var property in root.EnumerateObject())
                    {
                        if (property.Value.ValueKind == JsonValueKind.Array)
                        {
                            candidate = property.Value;
                            found = true;
                            break;
                        }
                    }
                }

                if (!found)
                    throw new AIServiceException($"Unexpected response from the AI service (embedding): {Describe(root)}");
            }

            if (candidate.ValueKind != JsonValueKind.Array)
                throw new AIServiceException($"Unexpected response from the AI service (embedding): {Describe(root)}");

            // Some services wrap a single vector as [[...]]
            if (candidate.GetArrayLength() == 1 && candidate[0].ValueKind == JsonValueKind.Array)
                candidate = candidate[0];

            return candidate;
        }

        private static JsonDocument ParseJson(string json)
        {
            try
            {
                return JsonDocument.Parse(json);
            }
            catch (JsonException ex)
            {
                throw new AIServiceException("The AI service returned a response that is not valid JSON.", false, ex);
            }
        }

        private static string Describe(JsonElement element)
        {
            if (element.ValueKind != JsonValueKind.Object)
                return $"a JSON {element.ValueKind}";

            var names = element.EnumerateObject().Select(p => p.Name);
            return "JSON object with properties [" + string.Join(", ", names) + "]";
        }
    }
}
