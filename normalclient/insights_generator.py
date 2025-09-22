from typing import List, Dict, Any
from storage.insights import get_users, get_user_insights, save_user_insights


class BasicInsightsGenerator:
    def __init__(self):
        """Initializes the basic insights generator."""
        pass

    def generate_spending_trend_insights(self, user_data: Dict[str, Any], spending_trend: Dict[str, Any]) -> List[str]:
        """Generates insights based on spending trends."""
        insights = []

        current_spending = spending_trend.get('current_month_spending', 0)
        last_spending = spending_trend.get('last_month_spending', 0)

        if current_spending == 0 and last_spending == 0:
            return insights

        user_name = user_data.get('firstName', 'User')

        if current_spending > last_spending:
            difference = current_spending - last_spending
            insights.append(
                f"Attention {user_name}! This month you spent ${difference:,.2f} more than last month. "
                f"Check the details to understand which categories increased your spending."
            )
        elif current_spending < last_spending:
            difference = last_spending - current_spending
            insights.append(
                f"Great job {user_name}! This month you saved ${difference:,.2f} compared to last month. "
                f"Keep it up and review which strategies worked best for you."
            )
        else:
            insights.append(
                f"Your spending remained stable this month, {user_name}. "
                f"Consistency at ${current_spending:,.2f} can be a good sign of financial control."
            )

        return insights

    def generate_top_categories_insights(self, user_data: Dict[str, Any], top_categories: List[Dict[str, Any]]) -> List[str]:
        """Generates insights based on top spending categories."""
        insights = []

        if not top_categories:
            return insights

        user_name = user_data.get('firstName', 'User')
        business_name = user_data.get('businessName', 'your business')

        top_category = top_categories[0]
        category_name = top_category.get('category', 'Unknown category')
        total_spent = abs(top_category.get('total_spent', 0))

        insights.append(
            f"{user_name}, your highest spending this month was in {category_name} with ${total_spent:,.2f}. "
            f"Is this expected for {business_name}? Check if you can optimize this category."
        )

        if len(top_categories) >= 3:
            total_top_3 = sum(abs(cat.get('total_spent', 0)) for cat in top_categories[:3])
            insights.append(
                f"Your top 3 categories represent ${total_top_3:,.2f} in spending. "
                f"Diversifying expenses can help reduce financial risks."
            )

        return insights

    def generate_cash_flow_insights(self, user_data: Dict[str, Any], cash_flow: List[Dict[str, Any]]) -> List[str]:
        """Generates insights based on cash flow analysis."""
        insights = []

        if len(cash_flow) < 2:
            return insights

        user_name = user_data.get('firstName', 'User')
        recent_months = cash_flow[-2:]

        for month_data in recent_months:
            income = month_data.get('total_income', 0)
            expenses = month_data.get('total_expenses', 0)
            period = month_data.get('period', 'Period')

            net_flow = income - expenses

            if net_flow < 0:
                insights.append(
                    f"In {period}, {user_name}, your expenses (${expenses:,.2f}) exceeded your income (${income:,.2f}). "
                    f"Consider reviewing non-essential expenses to balance your cash flow."
                )
            elif net_flow > income * 0.2:
                insights.append(
                    f"Great job {user_name}! In {period}, you saved ${net_flow:,.2f} "
                    f"({(net_flow/income)*100:.1f}% of your income). Consider investing this surplus."
                )

        return insights

    def generate_anomaly_insights(self, user_data: Dict[str, Any], anomalies: List[Dict[str, Any]]) -> List[str]:
        """Generates insights based on anomalous transactions."""
        insights = []

        if not anomalies:
            return insights

        user_name = user_data.get('firstName', 'User')

        if len(anomalies) == 1:
            anomaly = anomalies[0]
            amount = abs(anomaly.get('amount', 0))
            name = anomaly.get('name', 'Unknown transaction')

            insights.append(
                f"{user_name}, we detected an unusual transaction: {name} for ${amount:,.2f}. "
                f"Was this a planned purchase or does it require review?"
            )
        else:
            total_anomalous = sum(abs(a.get('amount', 0)) for a in anomalies)
            insights.append(
                f"Attention {user_name}! We detected {len(anomalies)} unusual transactions "
                f"totaling ${total_anomalous:,.2f}. We recommend reviewing these operations."
            )

        return insights

    def generate_peer_comparison_insights(self, user_data: Dict[str, Any], peer_comparison: Dict[str, Any]) -> List[str]:
        """Generates insights based on peer comparison."""
        insights = []

        user_spending = peer_comparison.get('user_spending_last_month', 0)
        peer_average = peer_comparison.get('peer_average_spending_last_month', 0)

        if user_spending == 0 or peer_average == 0:
            return insights

        user_name = user_data.get('firstName', 'User')
        industry = user_data.get('industry', 'your industry')

        difference_pct = ((user_spending - peer_average) / peer_average) * 100

        if difference_pct > 20:
            insights.append(
                f"{user_name}, you spent ${user_spending:,.2f} while the average in {industry} "
                f"is ${peer_average:,.2f} ({difference_pct:.1f}% more). "
                f"Do you have competitive advantages that justify this investment?"
            )
        elif difference_pct < -20:
            insights.append(
                f"Outstanding efficiency {user_name}! You spent ${user_spending:,.2f} vs "
                f"${peer_average:,.2f} average in {industry} ({abs(difference_pct):.1f}% less). "
                f"Your cost control is exemplary."
            )

        return insights

    def generate_subscription_insights(self, user_data: Dict[str, Any], subscriptions: List[Dict[str, Any]]) -> List[str]:
        """Generates insights based on recurring subscriptions."""
        insights = []

        if not subscriptions:
            return insights

        user_name = user_data.get('firstName', 'User')
        total_subscription_cost = sum(sub.get('average_cost', 0) for sub in subscriptions)

        if len(subscriptions) >= 5:
            insights.append(
                f"{user_name}, you have {len(subscriptions)} active subscriptions "
                f"costing ${abs(total_subscription_cost):,.2f} monthly. "
                f"Review if all are necessary to optimize expenses."
            )
        elif total_subscription_cost < -100:
            insights.append(
                f"Your subscriptions total ${abs(total_subscription_cost):,.2f} monthly, {user_name}. "
                f"Consider evaluating the ROI of each one for your business."
            )

        return insights

    def generate_basic_insights(self, user_data: Dict[str, Any], insights_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Generates all basic insights for a user."""
        all_insights = []
        data = insights_data.get('data', {})

        spending_insights = self.generate_spending_trend_insights(
            user_data, data.get('spending_trend', {})
        )
        for message in spending_insights:
            all_insights.append({
                'type': 'spending_trend_insight',
                'message': message
            })

        category_insights = self.generate_top_categories_insights(
            user_data, data.get('top_spending_categories', [])
        )
        for message in category_insights:
            all_insights.append({
                'type': 'top_categories_insight',
                'message': message
            })

        cash_flow_insights = self.generate_cash_flow_insights(
            user_data, data.get('monthly_cash_flow', [])
        )
        for message in cash_flow_insights:
            all_insights.append({
                'type': 'cash_flow_insight',
                'message': message
            })

        anomaly_insights = self.generate_anomaly_insights(
            user_data, data.get('anomaly_detection', [])
        )
        for message in anomaly_insights:
            all_insights.append({
                'type': 'anomaly_detection_insight',
                'message': message
            })

        peer_insights = self.generate_peer_comparison_insights(
            user_data, data.get('peer_spending_comparison', {})
        )
        for message in peer_insights:
            all_insights.append({
                'type': 'peer_comparison_insight',
                'message': message
            })

        subscription_insights = self.generate_subscription_insights(
            user_data, data.get('recurring_subscriptions', [])
        )
        for message in subscription_insights:
            all_insights.append({
                'type': 'subscription_insight',
                'message': message
            })

        return all_insights

    def generate_insights_by_type(self, user_data: Dict[str, Any], insights_data: Dict[str, Any], insight_type: str) -> List[Dict[str, Any]]:
        """Generates specific insights by type."""
        data = insights_data.get('data', {})
        insights = []

        if insight_type == 'spending_trend_insight':
            messages = self.generate_spending_trend_insights(
                user_data, data.get('spending_trend', {})
            )
            for message in messages:
                insights.append({
                    'type': 'spending_trend_insight',
                    'message': message
                })
        
        elif insight_type == 'top_categories_insight':
            messages = self.generate_top_categories_insights(
                user_data, data.get('top_spending_categories', [])
            )
            for message in messages:
                insights.append({
                    'type': 'top_categories_insight',
                    'message': message
                })
        
        elif insight_type == 'cash_flow_insight':
            messages = self.generate_cash_flow_insights(
                user_data, data.get('monthly_cash_flow', [])
            )
            for message in messages:
                insights.append({
                    'type': 'cash_flow_insight',
                    'message': message
                })
        
        elif insight_type == 'anomaly_detection_insight':
            messages = self.generate_anomaly_insights(
                user_data, data.get('anomaly_detection', [])
            )
            for message in messages:
                insights.append({
                    'type': 'anomaly_detection_insight',
                    'message': message
                })
        
        elif insight_type == 'peer_comparison_insight':
            messages = self.generate_peer_comparison_insights(
                user_data, data.get('peer_spending_comparison', {})
            )
            for message in messages:
                insights.append({
                    'type': 'peer_comparison_insight',
                    'message': message
                })
        
        elif insight_type == 'subscription_insight':
            messages = self.generate_subscription_insights(
                user_data, data.get('recurring_subscriptions', [])
            )
            for message in messages:
                insights.append({
                    'type': 'subscription_insight',
                    'message': message
                })

        return insights

    async def process_all_users(self, insight_type: str = None) -> Dict[str, Any]:
        """Processes all users and generates basic insights for each one."""
        try:
            users = get_users()

            results = {
                "total_users": len(users),
                "processed_successfully": 0,
                "errors": 0,
                "insights_generated": 0,
                "insight_type_filter": insight_type
            }

            for user in users:
                try:
                    user_id = str(user.get('id'))
                    user_insights = get_user_insights(user_id)

                    if insight_type:
                        basic_insights = self.generate_insights_by_type(user, user_insights, insight_type)
                    else:
                        basic_insights = self.generate_basic_insights(user, user_insights)

                    for insight in basic_insights:
                        save_user_insights(
                            user_id=user_id,
                            insight_type=insight['type'],
                            generated_message=insight['message'],
                            raw_data=user_insights
                        )

                    results["processed_successfully"] += 1
                    results["insights_generated"] += len(basic_insights)

                    filter_msg = f" ({insight_type})" if insight_type else ""
                    print(f"Processed user {user_id}: {len(basic_insights)} basic insights{filter_msg} generated")

                except Exception as e:
                    print(f"Error processing user {user.get('id', 'unknown')}: {str(e)}")
                    results["errors"] += 1
                    continue

            return results

        except Exception as e:
            raise Exception(f"Error processing users: {str(e)}")

    @staticmethod
    def get_available_insight_types() -> List[str]:
        """Returns the list of available insight types."""
        return [
            'spending_trend_insight',
            'top_categories_insight', 
            'cash_flow_insight',
            'anomaly_detection_insight',
            'peer_comparison_insight',
            'subscription_insight'
        ]
