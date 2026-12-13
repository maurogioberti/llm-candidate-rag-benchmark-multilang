using Rag.Candidates.Api.Contracts.Request;
using Rag.Candidates.Api.Contracts.Response;
using Rag.Candidates.Core.Application.UseCases;

namespace Rag.Candidates.Api.Endpoints;

public static class ChatEndpoints
{
    private const string IndexEndpoint = "/index";
    private const string ChatEndpoint = "/chat";
    private const string ErrorPrefix = "LLM/Index error: ";

    public static void MapChatEndpoints(this WebApplication app)
    {
        app.MapPost(IndexEndpoint, async (BuildIndexUseCase buildIndex) =>
        {
            try
            {
                var result = await buildIndex.ExecuteAsync();

                var response = new IndexedResponse(new IndexedData(
                    Candidates: result.Candidates,
                    Chunks: result.Chunks,
                    Points: result.Points,
                    Provider: result.Provider
                ));

                return Results.Json(response);
            }
            catch (Exception ex)
            {
                return ErrorResult(ex, StatusCodes.Status500InternalServerError);
            }
        });

        app.MapPost(ChatEndpoint, async (ChatRequest req, AskQuestionUseCase askQuestion) =>
        {
            try
            {
                var request = new Core.Application.DTOs.ChatRequestDto
                {
                    Question = req.Question,
                    Filters = req.Filters != null ? new Core.Application.DTOs.ChatFilters
                    {
                        Prepared = req.Filters.Prepared,
                        EnglishMin = req.Filters.EnglishMin,
                        CandidateIds = req.Filters.CandidateIds
                    } : null
                };

                var result = await askQuestion.ExecuteAsync(request);

                var response = new ChatResponse(
                    Answer: result.Answer,
                    Sources: result.Sources,
                    Metadata: result.Metadata
                );

                return Results.Json(response);
            }
            catch (Exception ex)
            {
                return ErrorResult(ex, StatusCodes.Status502BadGateway);
            }
        });
    }

    private static IResult ErrorResult(Exception ex, int statusCode)
    {
        return Results.Json(new { detail = $"{ErrorPrefix}{ex.Message}" }, statusCode: statusCode);
    }
}