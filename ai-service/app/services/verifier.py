import os
import json
from dotenv import load_dotenv
from app.services.openai_client import call_with_fallback
from app.services.web_search import TavilySearchProvider

load_dotenv()
tavily_search = TavilySearchProvider()

def verify_claim(claim: str, evidence_records: list | None = None) -> dict:
    try:
        evidence_lines = []
        sources = []
        if evidence_records:
            for record in evidence_records:
                if not isinstance(record, dict):
                    continue
                sources.append(
                    {
                        "name": record.get("title") or record.get("source_name") or "Unknown",
                        "url": record.get("url") or "",
                    }
                )
                evidence_lines.append(
                    f"Source: {record.get('title') or record.get('source_name') or 'Unknown'}\n"
                    f"URL: {record.get('url') or ''}\n"
                    f"Content: {record.get('relevant_text') or record.get('snippet') or ''}\n"
                )
        else:
            try:
                search_result = tavily_search.search(query=claim, search_depth="basic", max_results=3)
            except Exception as e:
                print(f"Tavily search failed: {e}")
                return {
                    "status": "FALSE",
                    "confidence": 50,
                    "actualFact": "",
                    "explanation": "Search failed.",
                    "sources": [],
                    "error": {
                        "code": "SEARCH_FAILED",
                        "message": "Tavily search service failed"
                    }
                }

            for result in search_result:
                evidence_lines.append(f"Source: {result.get('title', 'Unknown')}\nContent: {result.get('content', '')}\n")
                sources.append({"name": result.get('title', 'Unknown'), "url": result.get('url', '')})

        if not evidence_lines:
            return {
                "status": "FALSE",
                "confidence": 35,
                "actualFact": "",
                "explanation": "No supporting evidence was found.",
                "sources": sources,
                "error": {
                    "code": "NO_EVIDENCE_FOUND",
                    "message": "Tavily returned no search results"
                }
            }

        evidence_text = "\n".join(evidence_lines)
        
        with open("app/prompts/verify_claim.txt", "r") as f:
            prompt_template = f.read()
            
        prompt = prompt_template.replace("{claim}", claim).replace("{evidence}", evidence_text)
        
        # Add instruction to ensure JSON output
        prompt += "\nReturn your response as a valid JSON object."
        
        def _api_call(client):
            return client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"}
            )
            
        response = call_with_fallback(_api_call)
        
        print(f"Verifier OpenAI raw response: {response.choices[0].message.content}")
        
        raw_result = response.choices[0].message.content
        if not raw_result:
            return {
                "status": "FALSE",
                "confidence": 50,
                "actualFact": "",
                "explanation": "Verification failed due to an empty model response.",
                "sources": sources,
                "error": {
                    "code": "VERIFICATION_EMPTY_RESPONSE",
                    "message": "Model returned an empty verification response"
                }
            }

        try:
            result = json.loads(raw_result)
        except json.JSONDecodeError as json_error:
            print(f"Verifier JSON parse failed: {json_error}")
            return {
                "status": "FALSE",
                "confidence": 50,
                "actualFact": "",
                "explanation": "Verification failed due to malformed model output.",
                "sources": sources,
                "error": {
                    "code": "VERIFICATION_MALFORMED_JSON",
                    "message": "Model returned invalid JSON"
                }
            }

        if not isinstance(result, dict):
            return {
                "status": "FALSE",
                "confidence": 50,
                "actualFact": "",
                "explanation": "Verification failed due to malformed model output.",
                "sources": sources,
                "error": {
                    "code": "VERIFICATION_INVALID_SCHEMA",
                    "message": "Model returned an invalid verification payload"
                }
            }

        result["sources"] = sources
        result.setdefault("status", "FALSE")
        result.setdefault("confidence", 50)
        result.setdefault("actualFact", "")
        result.setdefault("explanation", "Verification completed.")
        
        print(f"Verifier result status: {result.get('status')}")
        
        return result
    except Exception as e:
        print(f"Error verifying claim: {e}")
        return {
            "status": "FALSE",
            "confidence": 50,
            "actualFact": "",
            "explanation": "Verification failed due to error.",
            "sources": [],
            "error": {
                "code": "VERIFICATION_FAILED",
                "message": str(e)
            }
        }
