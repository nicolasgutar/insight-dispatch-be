import json
from typing import List, Dict, Any
from vertexai.generative_models import GenerativeModel
import vertexai
from storage.insights import get_users, get_user_insights, save_user_insights


class InsightsGenerator:
    def __init__(self, project_id: str, location: str = "us-central1"):
        """Initializes the insights generator with GCP configuration."""
        self.project_id = project_id
        self.location = location
        self.model_name = "gemini-2.0-flash-lite-001"

        vertexai.init(project=project_id, location=location)
        print("initialized client")
        self.model = GenerativeModel(self.model_name)

    def generate_personalized_insights(self, user_data: Dict[str, Any], insights_data: Dict[str, Any]) -> List[str]:
        """Generates personalized insights for a user using the LLM."""
        try:
            prompt = self._build_prompt(user_data, insights_data)
            response = self.model.generate_content(prompt)
            messages = self._parse_llm_response(response.text)

            return messages

        except Exception as e:
            print(f"Error generating insights for user {user_data.get('id', 'unknown')}: {str(e)}")
            return []

    def _build_prompt(self, user_data: Dict[str, Any], insights_data: Dict[str, Any]) -> str:
        """Builds the prompt for the LLM based on user data and insights."""
        user_name = user_data.get('firstName', 'User')
        business_name = user_data.get('businessName', 'your business')
        industry = user_data.get('industry', 'your industry')

        spending_trend = insights_data.get('data', {}).get('spending_trend', {})
        current_spending = spending_trend.get('current_month_spending', 0)
        last_spending = spending_trend.get('last_month_spending', 0)
        spending_change = current_spending - last_spending

        top_categories = insights_data.get('data', {}).get('top_spending_categories', [])
        anomalies = insights_data.get('data', {}).get('anomaly_detection', [])
        peer_comparison = insights_data.get('data', {}).get('peer_spending_comparison', {})

        prompt = f"""
You are an expert financial assistant generating personalized and engaging insights for users of a fintech application.

USER INFORMATION:
- Name: {user_name}
- Business: {business_name}
- Industry: {industry}

FINANCIAL DATA:
- Current month spending: ${current_spending:,.2f}
- Last month spending: ${last_spending:,.2f}
- Change in spending: ${spending_change:,.2f}
- Top spending categories: {json.dumps(top_categories, indent=2)}
- Anomalous transactions: {len(anomalies)} detected
- Peer comparison: {json.dumps(peer_comparison, indent=2)}

INSTRUCTIONS:
1. Generate between 2 and 5 personalized, engaging messages
2. Each message should be specific to this user and their business context if possible
3. Use a conversational yet professional tone
4. Include specific numbers when relevant
5. Make subtle references to their industry/business when appropriate
6. Each message should motivate the user to explore more in the app

RESPONSE FORMAT:
Respond ONLY with a valid JSON in this format:
{{
    "messages": [
        "Message 1 here",
        "Message 2 here",
        "Message 3 here"
    ]
}}

EXAMPLES OF GOOD STYLE:
- "Your spending increased by $2,000 this month. Holiday inventory or unexpected expenses? Find out in the detailed analysis."
- "We detected an unusual transaction of $5,000. New equipment investment or something to review?"
- "You spend 23% more than similar businesses on technology. Opportunity to save or a competitive edge?"

Generate the insights now:
"""
        return prompt

    def _parse_llm_response(self, response_text: str) -> List[str]:
        """Parses the LLM response and extracts messages."""
        try:
            cleaned_response = response_text.strip()
            if cleaned_response.startswith('```json'):
                cleaned_response = cleaned_response[7:]
            if cleaned_response.endswith('```'):
                cleaned_response = cleaned_response[:-3]

            parsed_response = json.loads(cleaned_response)
            messages = parsed_response.get('messages', [])

            print("Messages", messages)

            return messages

        except json.JSONDecodeError:
            return ["Review your spending patterns for better financial decisions.",
                   "Explore your financial insights to optimize your budget."]

    async def process_all_users(self) -> Dict[str, Any]:
        """Processes all users and generates insights for each one."""
        try:
            users = get_users()

            results = {
                "total_users": len(users),
                "processed_successfully": 0,
                "errors": 0,
                "insights_generated": 0
            }

            for user in users:
                try:
                    user_id = str(user.get('id'))
                    user_insights = get_user_insights(user_id)
                    personalized_messages = self.generate_personalized_insights(user, user_insights)

                    print("Personalized messages type", type(personalized_messages))

                    for message in personalized_messages:
                        save_user_insights(
                            user_id=user_id,
                            insight_type="personalized_ai_insight",
                            generated_message=message,
                            raw_data=user_insights
                        )

                    results["processed_successfully"] += 1
                    results["insights_generated"] += len(personalized_messages)

                    print(f"Processed user {user_id}: {len(personalized_messages)} insights generated")

                except Exception as e:
                    print(f"Error processing user {user.get('id', 'unknown')}: {str(e)}")
                    results["errors"] += 1
                    continue

            return results

        except Exception as e:
            raise Exception(f"Error processing users: {str(e)}")
