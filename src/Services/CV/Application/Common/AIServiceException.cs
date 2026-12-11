namespace SmartRecruitment.Application.Common
{
    // Raised when the Python AI service cannot do what we asked.
    // IsRejection = true means the AI service understood us but refused the input (HTTP 4xx, e.g. unsupported file);
    // false means the service is unreachable, too slow, or broken (timeout, HTTP 5xx, malformed response).
    public class AIServiceException : Exception
    {
        public bool IsRejection { get; }

        public AIServiceException(string message, bool isRejection = false, Exception? innerException = null)
            : base(message, innerException)
        {
            this.IsRejection = isRejection;
        }
    }
}
