"""
AWS Lambda Function: Interest Calculator
Modernized version of COBOL interest calculation program
"""

import json
import boto3
import logging
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime, date
from typing import Dict, Any, List
import os
from botocore.exceptions import ClientError

# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# AWS clients
dynamodb = boto3.resource('dynamodb')
rds_client = boto3.client('rds-data')
sns = boto3.client('sns')
cloudwatch = boto3.client('cloudwatch')

# Configuration
CUSTOMER_TABLE = os.environ.get('CUSTOMER_TABLE', 'customer-accounts')
AUDIT_TABLE = os.environ.get('AUDIT_TABLE', 'interest-audit')
RDS_CLUSTER_ARN = os.environ.get('RDS_CLUSTER_ARN')
RDS_SECRET_ARN = os.environ.get('RDS_SECRET_ARN')
SNS_TOPIC_ARN = os.environ.get('SNS_TOPIC_ARN')
MIN_BALANCE_FOR_INTEREST = Decimal('1000.00')

def lambda_handler(event: Dict[str, Any], context) -> Dict[str, Any]:
    """
    Main Lambda handler for interest calculation
    
    Expected event structure:
    {
        "account_numbers": ["1234567890", "0987654321"],  # Optional: specific accounts
        "calculation_date": "2024-01-31",                 # Optional: defaults to today
        "dry_run": false                                  # Optional: defaults to false
    }
    """
    
    try:
        logger.info(f"Starting interest calculation process: {event}")
        
        # Parse input parameters
        account_numbers = event.get('account_numbers', [])
        calculation_date = event.get('calculation_date', date.today().isoformat())
        dry_run = event.get('dry_run', False)
        
        # Initialize metrics
        metrics = {
            'records_read': 0,
            'records_processed': 0,
            'records_updated': 0,
            'errors': 0,
            'total_interest_paid': Decimal('0.00'),
            'processing_start_time': datetime.utcnow().isoformat(),
            'dry_run': dry_run
        }
        
        # Get customer records
        customers = get_customer_accounts(account_numbers)
        metrics['records_read'] = len(customers)
        
        processed_accounts = []
        
        # Process each customer account
        for customer in customers:
            try:
                result = process_customer_account(customer, calculation_date, dry_run)
                if result:
                    processed_accounts.append(result)
                    metrics['records_processed'] += 1
                    if not dry_run and result['interest_amount'] > 0:
                        metrics['records_updated'] += 1
                        metrics['total_interest_paid'] += result['interest_amount']
                        
            except Exception as e:
                logger.error(f"Error processing account {customer.get('account_no', 'unknown')}: {str(e)}")
                metrics['errors'] += 1
        
        # Finalize processing
        metrics['processing_end_time'] = datetime.utcnow().isoformat()
        
        # Send metrics to CloudWatch
        send_cloudwatch_metrics(metrics)
        
        # Create audit record
        if not dry_run:
            create_audit_record(metrics, processed_accounts)
        
        # Send notification if not dry run
        if not dry_run and (metrics['errors'] > 0 or metrics['records_processed'] > 0):
            send_notification(metrics)
        
        logger.info(f"Interest calculation completed: {metrics}")
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Interest calculation completed successfully',
                'metrics': convert_decimals_to_float(metrics),
                'processed_accounts': len(processed_accounts)
            }, default=str)
        }
        
    except Exception as e:
        logger.error(f"Fatal error in interest calculation: {str(e)}")
        
        # Send error notification
        error_metrics = {
            'processing_start_time': datetime.utcnow().isoformat(),
            'errors': 1,
            'error_message': str(e)
        }
        send_error_notification(error_metrics)
        
        return {
            'statusCode': 500,
            'body': json.dumps({
                'message': 'Interest calculation failed',
                'error': str(e)
            })
        }

def get_customer_accounts(account_numbers: List[str] = None) -> List[Dict[str, Any]]:
    """
    Retrieve customer accounts from DynamoDB
    Equivalent to reading VSAM customer file in COBOL
    """
    
    table = dynamodb.Table(CUSTOMER_TABLE)
    customers = []
    
    try:
        if account_numbers:
            # Get specific accounts
            for account_no in account_numbers:
                response = table.get_item(Key={'account_no': account_no})
                if 'Item' in response:
                    customers.append(response['Item'])
        else:
            # Scan all active savings accounts
            response = table.scan(
                FilterExpression='account_type = :acc_type AND account_status = :status',
                ExpressionAttributeValues={
                    ':acc_type': 'SA',  # Savings Account
                    ':status': 'A'      # Active
                }
            )
            customers.extend(response['Items'])
            
            # Handle pagination
            while 'LastEvaluatedKey' in response:
                response = table.scan(
                    FilterExpression='account_type = :acc_type AND account_status = :status',
                    ExpressionAttributeValues={
                        ':acc_type': 'SA',
                        ':status': 'A'
                    },
                    ExclusiveStartKey=response['LastEvaluatedKey']
                )
                customers.extend(response['Items'])
                
    except ClientError as e:
        logger.error(f"Error reading customer table: {e}")
        raise
    
    return customers

def process_customer_account(customer: Dict[str, Any], calculation_date: str, dry_run: bool) -> Dict[str, Any]:
    """
    Calculate interest for a single customer account
    Equivalent to COBOL 2000-PROCESS-CUSTOMERS paragraph
    """
    
    account_no = customer['account_no']
    customer_name = customer['customer_name']
    current_balance = Decimal(str(customer['current_balance']))
    annual_rate = Decimal(str(customer['interest_rate']))
    
    logger.info(f"Processing account {account_no}: Balance={current_balance}, Rate={annual_rate}")
    
    # Calculate monthly interest rate (annual rate / 12)
    monthly_rate = annual_rate / Decimal('12')
    
    # Calculate interest amount
    interest_amount = Decimal('0.00')
    if current_balance > MIN_BALANCE_FOR_INTEREST:
        # Interest calculated on amount above minimum balance
        interest_bearing_balance = current_balance - MIN_BALANCE_FOR_INTEREST
        interest_amount = (interest_bearing_balance * monthly_rate).quantize(
            Decimal('0.01'), rounding=ROUND_HALF_UP
        )
    
    new_balance = current_balance + interest_amount
    
    # Create result record
    result = {
        'account_no': account_no,
        'customer_name': customer_name,
        'old_balance': current_balance,
        'interest_rate': annual_rate,
        'interest_amount': interest_amount,
        'new_balance': new_balance,
        'calculation_date': calculation_date,
        'processed_timestamp': datetime.utcnow().isoformat()
    }
    
    # Update account balance (if not dry run)
    if not dry_run and interest_amount > 0:
        update_account_balance(account_no, new_balance, calculation_date)
    
    return result

def update_account_balance(account_no: str, new_balance: Decimal, calculation_date: str) -> None:
    """
    Update account balance in DynamoDB and RDS
    Equivalent to COBOL 2200-UPDATE-DATABASE paragraph
    """
    
    try:
        # Update DynamoDB (primary data store)
        table = dynamodb.Table(CUSTOMER_TABLE)
        table.update_item(
            Key={'account_no': account_no},
            UpdateExpression='SET current_balance = :balance, last_update_date = :date',
            ExpressionAttributeValues={
                ':balance': new_balance,
                ':date': calculation_date
            }
        )
        
        # Update RDS (for reporting and compliance)
        if RDS_CLUSTER_ARN:
            rds_client.execute_statement(
                resourceArn=RDS_CLUSTER_ARN,
                secretArn=RDS_SECRET_ARN,
                database='banking',
                sql="""
                    UPDATE customer_accounts 
                    SET current_balance = :balance, 
                        last_update_date = :date
                    WHERE account_no = :account_no
                """,
                parameters=[
                    {'name': 'balance', 'value': {'doubleValue': float(new_balance)}},
                    {'name': 'date', 'value': {'stringValue': calculation_date}},
                    {'name': 'account_no', 'value': {'stringValue': account_no}}
                ]
            )
        
        logger.info(f"Updated balance for account {account_no}: {new_balance}")
        
    except Exception as e:
        logger.error(f"Failed to update account {account_no}: {str(e)}")
        raise

def create_audit_record(metrics: Dict[str, Any], processed_accounts: List[Dict[str, Any]]) -> None:
    """
    Create audit trail record in DynamoDB
    """
    
    try:
        table = dynamodb.Table(AUDIT_TABLE)
        
        audit_record = {
            'audit_id': f"interest_calc_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}",
            'processing_date': metrics['processing_start_time'][:10],
            'records_read': metrics['records_read'],
            'records_processed': metrics['records_processed'],
            'records_updated': metrics['records_updated'],
            'errors': metrics['errors'],
            'total_interest_paid': metrics['total_interest_paid'],
            'processing_duration_seconds': calculate_duration(
                metrics['processing_start_time'], 
                metrics['processing_end_time']
            ),
            'processed_accounts': processed_accounts,
            'created_timestamp': datetime.utcnow().isoformat()
        }
        
        table.put_item(Item=audit_record)
        logger.info(f"Created audit record: {audit_record['audit_id']}")
        
    except Exception as e:
        logger.error(f"Failed to create audit record: {str(e)}")

def send_cloudwatch_metrics(metrics: Dict[str, Any]) -> None:
    """
    Send processing metrics to CloudWatch
    """
    
    try:
        cloudwatch.put_metric_data(
            Namespace='Banking/InterestCalculation',
            MetricData=[
                {
                    'MetricName': 'RecordsProcessed',
                    'Value': metrics['records_processed'],
                    'Unit': 'Count'
                },
                {
                    'MetricName': 'RecordsUpdated', 
                    'Value': metrics['records_updated'],
                    'Unit': 'Count'
                },
                {
                    'MetricName': 'ProcessingErrors',
                    'Value': metrics['errors'],
                    'Unit': 'Count'
                },
                {
                    'MetricName': 'TotalInterestPaid',
                    'Value': float(metrics['total_interest_paid']),
                    'Unit': 'None'
                }
            ]
        )
        
    except Exception as e:
        logger.error(f"Failed to send CloudWatch metrics: {str(e)}")

def send_notification(metrics: Dict[str, Any]) -> None:
    """
    Send completion notification via SNS
    """
    
    if not SNS_TOPIC_ARN:
        return
        
    try:
        message = f"""
Monthly Interest Calculation Completed Successfully

Processing Date: {metrics['processing_start_time'][:10]}
Records Read: {metrics['records_read']}
Records Processed: {metrics['records_processed']}
Records Updated: {metrics['records_updated']}
Total Interest Paid: ${metrics['total_interest_paid']}
Errors: {metrics['errors']}

Duration: {calculate_duration(metrics['processing_start_time'], metrics['processing_end_time'])} seconds

AWS Lambda Function: interest-calculator
        """
        
        sns.publish(
            TopicArn=SNS_TOPIC_ARN,
            Subject='Monthly Interest Calculation - Success',
            Message=message.strip()
        )
        
    except Exception as e:
        logger.error(f"Failed to send notification: {str(e)}")

def send_error_notification(error_metrics: Dict[str, Any]) -> None:
    """
    Send error notification via SNS
    """
    
    if not SNS_TOPIC_ARN:
        return
        
    try:
        message = f"""
*** URGENT: Monthly Interest Calculation Failed ***

Processing Date: {error_metrics['processing_start_time'][:10]}
Error: {error_metrics.get('error_message', 'Unknown error')}

IMMEDIATE ACTION REQUIRED:
1. Check Lambda function logs in CloudWatch
2. Verify DynamoDB and RDS connectivity
3. Validate input data integrity
4. Contact development team if issue persists

AWS Lambda Function: interest-calculator
        """
        
        sns.publish(
            TopicArn=SNS_TOPIC_ARN,
            Subject='URGENT: Interest Calculation Failed',
            Message=message.strip()
        )
        
    except Exception as e:
        logger.error(f"Failed to send error notification: {str(e)}")

def calculate_duration(start_time: str, end_time: str) -> int:
    """Calculate processing duration in seconds"""
    
    start = datetime.fromisoformat(start_time.replace('Z', '+00:00'))
    end = datetime.fromisoformat(end_time.replace('Z', '+00:00'))
    return int((end - start).total_seconds())

def convert_decimals_to_float(obj):
    """Convert Decimal objects to float for JSON serialization"""
    
    if isinstance(obj, dict):
        return {key: convert_decimals_to_float(value) for key, value in obj.items()}
    elif isinstance(obj, list):
        return [convert_decimals_to_float(item) for item in obj]
    elif isinstance(obj, Decimal):
        return float(obj)
    else:
        return obj