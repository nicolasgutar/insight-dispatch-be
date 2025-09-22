import os
from fastapi import APIRouter, HTTPException, Path, Query, Body
from fastapi.responses import StreamingResponse
from typing import Optional, Dict, Any, List
from pydantic import BaseModel
import csv
import io
from aiclient.insights_generator import InsightsGenerator
from normalclient.insights_generator import BasicInsightsGenerator
from storage.insights import save_user_insights, get_ai_insights, get_non_ai_insights, get_non_ai_insights_export, batch_dismiss_insights

router = APIRouter()


class BatchDismissRequest(BaseModel):
    insight_ids: List[str]


@router.post("/user/{user_id}/insights/complete")
async def generate_complete_insights_route(
        user_id: str = Path(..., description="User ID")
):
    """
    Generates both AI insights and basic insights for a specific user.
    """
    try:
        import os
        from aiclient.insights_generator import InsightsGenerator
        from normalclient.insights_generator import BasicInsightsGenerator
        from storage.insights import get_users, get_user_insights

        # Verify that the user exists
        users = get_users()
        user_data = next((user for user in users if str(user.get('id')) == user_id), None)

        if not user_data:
            raise HTTPException(status_code=404, detail=f"User with ID {user_id} not found")

        # Get user insights
        user_insights = get_user_insights(user_id)

        results = {
            "user_id": user_id,
            "ai_insights": {
                "status": "error",
                "messages": [],
                "error": None
            },
            "basic_insights": {
                "status": "error",
                "messages": [],
                "error": None
            }
        }

        # Generate AI insights
        try:
            project_id = os.getenv("GCP_PROJECT_ID")
            location = os.getenv("GCP_LOCATION", "us-central1")

            if project_id:
                ai_generator = InsightsGenerator(project_id=project_id, location=location)
                ai_messages = ai_generator.generate_personalized_insights(user_data, user_insights)

                # Save AI insights
                for message in ai_messages:
                    save_user_insights(
                        user_id=user_id,
                        insight_type="personalized_ai_insight",
                        generated_message=message,
                        raw_data=user_insights
                    )

                results["ai_insights"]["status"] = "success"
                results["ai_insights"]["messages"] = ai_messages
            else:
                results["ai_insights"]["error"] = "GCP_PROJECT_ID not configured"

        except Exception as e:
            results["ai_insights"]["error"] = str(e)

        # Generate basic insights
        try:
            basic_generator = BasicInsightsGenerator()
            basic_insights = basic_generator.generate_basic_insights(user_data, user_insights)

            # Save basic insights with specific types
            basic_messages = []
            for insight in basic_insights:
                save_user_insights(
                    user_id=user_id,
                    insight_type=insight['type'],
                    generated_message=insight['message'],
                    raw_data=user_insights
                )
                basic_messages.append(insight['message'])

            results["basic_insights"]["status"] = "success"
            results["basic_insights"]["messages"] = basic_messages

        except Exception as e:
            results["basic_insights"]["error"] = str(e)

        # Calculate totals
        total_insights = len(results["ai_insights"]["messages"]) + len(results["basic_insights"]["messages"])

        return {
            "status": "completed",
            "message": f"Generated {total_insights} insights for user {user_id}",
            "data": results
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/insights")
async def generate_insights_route():
    """
    Generates personalized insights for all users using AI.
    This process may take several minutes depending on the number of users.
    """
    try:
        # Get GCP configuration from environment variables
        project_id = os.getenv("GCP_PROJECT_ID")
        location = os.getenv("GCP_LOCATION", "us-central1")

        if not project_id:
            raise HTTPException(
                status_code=500,
                detail="GCP_PROJECT_ID environment variable is not set"
            )

        # Initialize insights generator
        insights_generator = InsightsGenerator(project_id=project_id, location=location)

        # Process all users
        results = await insights_generator.process_all_users()

        return {
            "status": "success",
            "message": "Insights generation completed",
            "results": results
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/insights/basic")
async def generate_basic_insights_route(
    insight_type: Optional[str] = Query(
        None,
        description="Specific type of insight to generate. Available options: spending_trend_insight, top_categories_insight, cash_flow_insight, anomaly_detection_insight, peer_comparison_insight, subscription_insight"
    )
):
    """
    Generates basic insights for all users using conditional logic (without AI).
    This process is faster than the AI-powered generator.

    Parameters:
    - insight_type: (Optional) Specific type of insight to generate. If not specified, generates all types.

    Available insight types:
    - spending_trend_insight: Insights about monthly spending trends
    - top_categories_insight: Insights about top spending categories
    - cash_flow_insight: Insights about cash flow analysis
    - anomaly_detection_insight: Insights about anomalous transactions
    - peer_comparison_insight: Insights comparing with industry peers
    - subscription_insight: Insights about recurring subscriptions

    Usage examples:
    - POST /insights/basic - Generates all insight types
    - POST /insights/basic?insight_type=spending_trend_insight - Only spending trend insights
    - POST /insights/basic?insight_type=anomaly_detection_insight - Only anomaly insights
    """
    try:
        # Validate insight type if provided
        if insight_type:
            available_types = BasicInsightsGenerator.get_available_insight_types()
            if insight_type not in available_types:
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid insight_type '{insight_type}'. Available options: {', '.join(available_types)}"
                )

        # Initialize basic insights generator
        basic_generator = BasicInsightsGenerator()

        # Process all users with type filter if specified
        results = await basic_generator.process_all_users(insight_type=insight_type)

        # Prepare response message
        type_message = f" of type '{insight_type}'" if insight_type else ""
        filter_info = f" (filtered by: {insight_type})" if insight_type else " (all types)"

        return {
            "status": "success",
            "message": f"Basic insights{type_message} generation completed{filter_info}",
            "results": results
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health")
async def health_check():
    """
    Simple endpoint to verify that the service is running.
    """
    return {"status": "healthy", "message": "Insights service is running"}


@router.get("/insights/ai")
async def get_ai_insights_route():
    """
    Gets all insights of type 'personalized_ai_insight' from the database.
    """
    try:
        ai_insights = get_ai_insights()

        return {
            "status": "success",
            "message": f"Retrieved {len(ai_insights)} AI insights",
            "total_insights": len(ai_insights),
            "data": ai_insights
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/insights/non-ai")
async def get_non_ai_insights_route(
    insight_id: Optional[str] = Query(None, description="Filter by specific insight_id (supports wildcards with *)"),
    user_id: Optional[str] = Query(None, description="Filter by specific user_id (supports wildcards with *)"),
    insight_type: Optional[str] = Query(None, description="Filter by specific insight type (supports wildcards with *)"),
    generated_message: Optional[str] = Query(None, description="Search text in generated message"),
    created_at: Optional[str] = Query(None, description="Filter by creation date (YYYY-MM-DD)"),
    created_at_from: Optional[str] = Query(None, description="Filter from date (YYYY-MM-DD)"),
    created_at_to: Optional[str] = Query(None, description="Filter to date (YYYY-MM-DD)"),
    is_read: Optional[bool] = Query(None, description="Filter by read status"),
    is_dismissed: Optional[bool] = Query(None, description="Filter by dismissed status"),
    is_sent: Optional[bool] = Query(None, description="Filter by sent status"),
    page: int = Query(1, ge=1, description="Page number (starting from 1)"),
    limit: int = Query(10, ge=1, le=100, description="Number of items per page (maximum 100)")
):
    """
    Gets all insights that are NOT of type 'personalized_ai_insight' from the database.
    Allows filtering by any column except raw_data and supports pagination.

    Pagination Parameters:
    - page: Page number (starting from 1)
    - limit: Number of items per page (1-100, default 10)

    Usage examples:
    - /insights/non-ai?page=1&limit=20 - First page with 20 items
    - /insights/non-ai?user_id=123&page=2&limit=5 - Second page of insights for specific user
    - /insights/non-ai?insight_type=spending_trend&page=1&limit=50 - First page of trend insights
    - /insights/non-ai?is_read=false&page=3&limit=25 - Third page of unread insights
    """
    try:
        # Build filters dynamically
        filters = {}

        # Simple filters
        if insight_id is not None:
            filters['insight_id'] = insight_id
        if user_id is not None:
            filters['user_id'] = user_id
        if insight_type is not None:
            filters['insight_type'] = insight_type
        if generated_message is not None:
            filters['generated_message'] = generated_message
        if is_read is not None:
            filters['is_read'] = is_read
        if is_dismissed is not None:
            filters['is_dismissed'] = is_dismissed
        if is_sent is not None:
            filters['is_sent'] = is_sent

        # Date filters
        if created_at is not None:
            filters['created_at'] = created_at
        elif created_at_from is not None or created_at_to is not None:
            date_filter = {}
            if created_at_from is not None:
                date_filter['from'] = created_at_from
            if created_at_to is not None:
                date_filter['to'] = created_at_to
            filters['created_at'] = date_filter

        # Call function with filters and pagination
        result = get_non_ai_insights(
            filters=filters if filters else None,
            page=page,
            limit=limit
        )

        # Prepare descriptive message
        filter_descriptions = []
        if filters:
            for key, value in filters.items():
                if key == 'created_at' and isinstance(value, dict):
                    if 'from' in value and 'to' in value:
                        filter_descriptions.append(f"created between {value['from']} and {value['to']}")
                    elif 'from' in value:
                        filter_descriptions.append(f"created after {value['from']}")
                    elif 'to' in value:
                        filter_descriptions.append(f"created before {value['to']}")
                else:
                    filter_descriptions.append(f"{key}={value}")

        filter_message = f" with filters: {', '.join(filter_descriptions)}" if filter_descriptions else ""
        pagination_info = result['pagination']

        return {
            "status": "success",
            "message": f"Retrieved {len(result['data'])} non-AI insights{filter_message} (page {page} of {pagination_info['total_pages']})",
            "filters_applied": filters if filters else None,
            "pagination": pagination_info,
            "data": result['data']
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/insights/non-ai/csv")
async def export_non_ai_insights_to_csv_route(
    insight_id: Optional[str] = Query(None, description="Filter by specific insight_id (supports wildcards with *)"),
    user_id: Optional[str] = Query(None, description="Filter by specific user_id (supports wildcards with *)"),
    insight_type: Optional[str] = Query(None, description="Filter by specific insight type (supports wildcards with *)"),
    generated_message: Optional[str] = Query(None, description="Search text in generated message"),
    created_at: Optional[str] = Query(None, description="Filter by creation date (YYYY-MM-DD)"),
    created_at_from: Optional[str] = Query(None, description="Filter from date (YYYY-MM-DD)"),
    created_at_to: Optional[str] = Query(None, description="Filter to date (YYYY-MM-DD)"),
    is_read: Optional[bool] = Query(None, description="Filter by read status"),
    is_dismissed: Optional[bool] = Query(None, description="Filter by dismissed status"),
    is_sent: Optional[bool] = Query(None, description="Filter by sent status")
):
    """
    Exports insights that are NOT of type 'personalized_ai_insight' to a CSV file.
    Allows filtering by any column except raw_data.
    Includes associated user information (name, company, industry, etc.).

    Usage examples:
    - /insights/non-ai/csv?user_id=123 - Export insights for specific user
    - /insights/non-ai/csv?insight_type=spending_trend - Export spending trend insights
    - /insights/non-ai/csv?is_read=false - Export unread insights
    """
    try:
        # Build filters dynamically
        filters = {}

        # Simple filters
        if insight_id is not None:
            filters['insight_id'] = insight_id
        if user_id is not None:
            filters['user_id'] = user_id
        if insight_type is not None:
            filters['insight_type'] = insight_type
        if generated_message is not None:
            filters['generated_message'] = generated_message
        if is_read is not None:
            filters['is_read'] = is_read
        if is_dismissed is not None:
            filters['is_dismissed'] = is_dismissed
        if is_sent is not None:
            filters['is_sent'] = is_sent

        # Date filters
        if created_at is not None:
            filters['created_at'] = created_at
        elif created_at_from is not None or created_at_to is not None:
            date_filter = {}
            if created_at_from is not None:
                date_filter['from'] = created_at_from
            if created_at_to is not None:
                date_filter['to'] = created_at_to
            filters['created_at'] = date_filter

        # Get non-AI insights with applied filters
        insights_data = get_non_ai_insights_export(filters=filters if filters else None)

        if not insights_data:
            raise HTTPException(status_code=404, detail="No insights found with the specified filters")

        # Create CSV file in memory
        output = io.StringIO()
        writer = csv.writer(output)

        # Write headers
        if insights_data:
            headers = [
                'insight_id', 'user_id', 'insight_type', 'generated_message', 'created_at',
                'is_read', 'is_dismissed', 'is_sent', 'user_name', 'user_email', 'user_business_name'
            ]
            writer.writerow(headers)

            # Write data
            for insight in insights_data:
                row = [
                    insight.get('insight_id', ''),
                    insight.get('user_id', ''),
                    insight.get('insight_type', ''),
                    insight.get('generated_message', '').replace('\n', ' ').replace('\r', ' '),  # Clean line breaks
                    insight.get('created_at', ''),
                    insight.get('is_read', ''),
                    insight.get('is_dismissed', ''),
                    insight.get('is_sent', ''),
                    insight.get('user_name', ''),
                    insight.get('user_email', ''),
                    insight.get('user_business_name', '')
                ]
                writer.writerow(row)

        # Prepare CSV content for response
        csv_content = output.getvalue()
        output.close()

        # Create generator for streaming response
        def iter_csv():
            yield csv_content

        # Generate filename with timestamp
        from datetime import datetime
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"non_ai_insights_export_{timestamp}.csv"

        return StreamingResponse(
            iter_csv(),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/insights/non-ai/dismiss")
async def dismiss_non_ai_insights_route(
    request: BatchDismissRequest
):
    """
    Dismiss multiple non-AI insights at once.
    This endpoint allows users to dismiss several insights by providing a list of IDs.

    Expected body:
    {
        "insight_ids": ["insight-id-1", "insight-id-2", "insight-id-3"]
    }
    
    Usage examples:
    - POST /insights/non-ai/dismiss with body: {"insight_ids": ["abc123", "def456"]}
    - Response includes detailed operation statistics
    """
    try:
        # Validate ID list
        if not request.insight_ids or not isinstance(request.insight_ids, list):
            raise HTTPException(status_code=400, detail="insight_ids must be a non-empty list")
        
        if len(request.insight_ids) == 0:
            raise HTTPException(status_code=400, detail="insight_ids list cannot be empty")

        # Dismiss insights in batch
        result = batch_dismiss_insights(request.insight_ids)

        # Prepare detailed response message
        total_requested = len(request.insight_ids)
        updated_count = result["updated_count"]
        not_found_count = result["not_found_count"]
        already_dismissed_count = result["already_dismissed_count"]
        
        message_parts = [f"Processed {total_requested} insight IDs"]

        if updated_count > 0:
            message_parts.append(f"{updated_count} marked as dismissed")
        if already_dismissed_count > 0:
            message_parts.append(f"{already_dismissed_count} were already dismissed")
        if not_found_count > 0:
            message_parts.append(f"{not_found_count} not found")

        return {
            "status": "success",
            "message": ". ".join(message_parts),
            "summary": {
                "total_requested": total_requested,
                "updated_count": updated_count,
                "not_found_count": not_found_count,
                "already_dismissed_count": already_dismissed_count
            },
            "details": result["insight_ids"]
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
