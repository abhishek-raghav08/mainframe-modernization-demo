"""
AWS Lambda Function: Data Validator
Validates customer data integrity before and after interest calculation
"""

import json
import boto3
import logging
from decimal import Decimal
from datetime import datetime
from typing import Dict, Any, List, Optional
import os
from botocore.exceptions import ClientError

# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# AWS clients
dynamodb = boto3.resource('dynamodb')
rds_client = boto3.client('rds-data')
sns = boto3.client('sns')
s3 = boto3.client('s3')

# Configuration
CUSTOMER_TABLE = os.environ.get('CUSTOMER_TABLE', 'customer-accounts')
VALIDATION_BUCKET = os.environ.get('VALIDATION_BUCKET')
SNS_TOPIC_ARN = os.environ.get('SNS_TOPIC_ARN')
RDS_CLUSTER_ARN = os.environ.get('RDS_CLUSTER_ARN')
RDS_SECRET_ARN = os.environ.get('RDS_SECRET_ARN')

def lambda_handler(event: Dict[str, Any], context) -> Dict[str, Any]:
    """
    Main Lambda handler for data validation
    
    Expected event structure:
    {
        "validation_type": "pre_processing" | "post_processing",
        "reference_date": "2024-01-31",
        "account_numbers": ["1234567890"],  # Optional: specific accounts
        "create_report": true               # Optional: generate validation report
    }
    """
    
    try:
        logger.info(f"Starting data validation: {event}")
        
        # Parse input parameters
        validation_type = event.get('validation_type', 'pre_processing')
        reference_date = event.get('reference_date', datetime.now().strftime('%Y-%m-%d'))
        account_numbers = event.get('account_numbers', [])
        create_report = event.get('create_report', True)
        
        # Initialize validation results
        validation_results = {
            'validation_type': validation_type,
            'reference_date': reference_date,
            'validation_timestamp': datetime.utcnow().isoformat(),
            'accounts_validated': 0,
            'validation_errors': [],
            'business_rule_violations': [],
            'data_quality_issues': [],
            'summary': {
                'total_accounts': 0,
                'valid_accounts': 0,
                'invalid_accounts': 0,
                'total_balance': Decimal('0.00'),
                'accounts_with_issues': 0
            }
        }
        
        # Perform validation
        if validation_type == 'pre_processing':
            validation_results = perform_pre_processing_validation(
                validation_results, account_numbers, reference_date
            )
        elif validation_type == 'post_processing':
            validation_results = perform_post_processing_validation(
                validation_results, account_numbers, reference_date
            )
        else:
            raise ValueError(f"Invalid validation type: {validation_type}")
        
        # Generate validation report
        if create_report:
            report_url = generate_validation_report(validation_results)
            validation_results['report_url'] = report_url
        
        # Send notifications if issues found
        if validation_results['validation_errors'] or validation_results['business_rule_violations']:
            send_validation_alert(validation_results)
        
        logger.info(f"Data validation completed: {validation_results['summary']}")
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Data validation completed',
                'validation_results': convert_decimals_to_float(validation_results)
            }, default=str)
        }
        
    except Exception as e:
        logger.error(f"Data validation failed: {str(e)}")
        return {
            'statusCode': 500,
            'body': json.dumps({
                'message': 'Data validation failed',
                'error': str(e)
            })
        }

def perform_pre_processing_validation(
    validation_results: Dict[str, Any], 
    account_numbers: List[str], 
    reference_date: str
) -> Dict[str, Any]:
    """
    Validate data before interest calculation processing
    Equivalent to mainframe pre-processing validation
    """
    
    logger.info("Performing pre-processing validation")
    
    # Get customer accounts
    customers = get_customer_accounts(account_numbers)
    validation_results['summary']['total_accounts'] = len(customers)
    
    for customer in customers:
        validation_results['accounts_validated'] += 1
        account_no = customer['account_no']
        
        try:
            # Validate account data integrity
            account_valid = True
            
            # Check required fields
            required_fields = ['account_no', 'customer_name', 'current_balance', 'interest_rate', 'account_type']
            for field in required_fields:
                if field not in customer or customer[field] is None:
                    validation_results['validation_errors'].append({
                        'account_no': account_no,
                        'error_type': 'MISSING_REQUIRED_FIELD',
                        'error_message': f"Missing required field: {field}"
                    })
                    account_valid = False
            
            if not account_valid:
                validation_results['summary']['invalid_accounts'] += 1
                continue
            
            # Validate data types and ranges
            current_balance = Decimal(str(customer['current_balance']))
            interest_rate = Decimal(str(customer['interest_rate']))
            
            # Balance validation
            if current_balance < 0:
                validation_results['business_rule_violations'].append({
                    'account_no': account_no,
                    'violation_type': 'NEGATIVE_BALANCE',
                    'current_value': float(current_balance),
                    'message': 'Account has negative balance'
                })
                account_valid = False
            
            if current_balance > Decimal('10000000.00'):  # $10M limit
                validation_results['business_rule_violations'].append({
                    'account_no': account_no,
                    'violation_type': 'BALANCE_TOO_HIGH',
                    'current_value': float(current_balance),
                    'message': 'Account balance exceeds maximum allowed'
                })
                account_valid = False
            
            # Interest rate validation
            if interest_rate < 0 or interest_rate > Decimal('0.20'):  # 0-20% range
                validation_results['business_rule_violations'].append({
                    'account_no': account_no,
                    'violation_type': 'INVALID_INTEREST_RATE',
                    'current_value': float(interest_rate),
                    'message': 'Interest rate outside valid range (0-20%)'
                })
                account_valid = False
            
            # Account type validation
            valid_account_types = ['SA', 'CA', 'MM', 'CD']
            if customer['account_type'] not in valid_account_types:
                validation_results['validation_errors'].append({
                    'account_no': account_no,
                    'error_type': 'INVALID_ACCOUNT_TYPE',
                    'error_message': f"Invalid account type: {customer['account_type']}"
                })
                account_valid = False
            
            # Only process savings accounts for interest calculation
            if customer['account_type'] != 'SA':
                validation_results['data_quality_issues'].append({
                    'account_no': account_no,
                    'issue_type': 'NON_SAVINGS_ACCOUNT',
                    'message': 'Account is not a savings account - will be skipped'
                })
            
            # Account status validation
            if customer.get('account_status') != 'A':
                validation_results['data_quality_issues'].append({
                    'account_no': account_no,
                    'issue_type': 'INACTIVE_ACCOUNT',
                    'message': 'Account is not active - will be skipped'
                })
            
            # Cross-reference with RDS if available
            if RDS_CLUSTER_ARN:
                rds_balance = get_rds_balance(account_no)
                if rds_balance and abs(current_balance - rds_balance) > Decimal('0.01'):
                    validation_results['data_quality_issues'].append({
                        'account_no': account_no,
                        'issue_type': 'BALANCE_MISMATCH',
                        'dynamodb_balance': float(current_balance),
                        'rds_balance': float(rds_balance),
                        'message': 'Balance mismatch between DynamoDB and RDS'
                    })
                    account_valid = False
            
            # Update summary
            if account_valid:
                validation_results['summary']['valid_accounts'] += 1
                validation_results['summary']['total_balance'] += current_balance
            else:
                validation_results['summary']['invalid_accounts'] += 1
                validation_results['summary']['accounts_with_issues'] += 1
            
        except Exception as e:
            validation_results['validation_errors'].append({
                'account_no': account_no,
                'error_type': 'PROCESSING_ERROR',
                'error_message': f"Error validating account: {str(e)}"
            })
            validation_results['summary']['invalid_accounts'] += 1
    
    return validation_results

def perform_post_processing_validation(
    validation_results: Dict[str, Any], 
    account_numbers: List[str], 
    reference_date: str
) -> Dict[str, Any]:
    """
    Validate data after interest calculation processing
    Equivalent to mainframe post-processing reconciliation
    """
    
    logger.info("Performing post-processing validation")
    
    # Get processed accounts from audit table
    audit_records = get_recent_audit_records(reference_date)
    
    if not audit_records:
        validation_results['validation_errors'].append({
            'error_type': 'NO_AUDIT_RECORDS',
            'error_message': f'No audit records found for date: {reference_date}'
        })
        return validation_results
    
    latest_audit = max(audit_records, key=lambda x: x['created_timestamp'])
    processed_accounts = latest_audit.get('processed_accounts', [])
    
    validation_results['summary']['total_accounts'] = len(processed_accounts)
    
    for processed_account in processed_accounts:
        validation_results['accounts_validated'] += 1
        account_no = processed_account['account_no']
        
        try:
            # Get current account state
            current_customer = get_customer_account(account_no)
            if not current_customer:
                validation_results['validation_errors'].append({
                    'account_no': account_no,
                    'error_type': 'ACCOUNT_NOT_FOUND',
                    'error_message': 'Account not found in current data'
                })
                continue
            
            # Validate interest calculation
            expected_balance = processed_account['new_balance']
            current_balance = Decimal(str(current_customer['current_balance']))
            
            if abs(expected_balance - current_balance) > Decimal('0.01'):
                validation_results['validation_errors'].append({
                    'account_no': account_no,
                    'error_type': 'BALANCE_RECONCILIATION_ERROR',
                    'expected_balance': float(expected_balance),
                    'current_balance': float(current_balance),
                    'error_message': 'Balance does not match expected post-processing value'
                })
                validation_results['summary']['invalid_accounts'] += 1
            else:
                validation_results['summary']['valid_accounts'] += 1
                validation_results['summary']['total_balance'] += current_balance
            
            # Validate interest amount calculation
            old_balance = processed_account['old_balance']
            interest_amount = processed_account['interest_amount']
            calculated_new_balance = old_balance + interest_amount
            
            if abs(calculated_new_balance - expected_balance) > Decimal('0.01'):
                validation_results['business_rule_violations'].append({
                    'account_no': account_no,
                    'violation_type': 'INTEREST_CALCULATION_ERROR',
                    'old_balance': float(old_balance),
                    'interest_amount': float(interest_amount),
                    'calculated_balance': float(calculated_new_balance),
                    'expected_balance': float(expected_balance),
                    'message': 'Interest calculation does not reconcile'
                })
            
        except Exception as e:
            validation_results['validation_errors'].append({
                'account_no': account_no,
                'error_type': 'VALIDATION_ERROR',
                'error_message': f"Error validating processed account: {str(e)}"
            })
            validation_results['summary']['invalid_accounts'] += 1
    
    return validation_results

def get_customer_accounts(account_numbers: List[str] = None) -> List[Dict[str, Any]]:
    """Get customer accounts from DynamoDB"""
    
    table = dynamodb.Table(CUSTOMER_TABLE)
    customers = []
    
    try:
        if account_numbers:
            for account_no in account_numbers:
                response = table.get_item(Key={'account_no': account_no})
                if 'Item' in response:
                    customers.append(response['Item'])
        else:
            # Scan active savings accounts
            response = table.scan(
                FilterExpression='account_type = :acc_type AND account_status = :status',
                ExpressionAttributeValues={
                    ':acc_type': 'SA',
                    ':status': 'A'
                }
            )
            customers.extend(response['Items'])
            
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

def get_customer_account(account_no: str) -> Optional[Dict[str, Any]]:
    """Get single customer account"""
    
    table = dynamodb.Table(CUSTOMER_TABLE)
    
    try:
        response = table.get_item(Key={'account_no': account_no})
        return response.get('Item')
    except ClientError as e:
        logger.error(f"Error getting account {account_no}: {e}")
        return None

def get_rds_balance(account_no: str) -> Optional[Decimal]:
    """Get account balance from RDS for cross-reference"""
    
    if not RDS_CLUSTER_ARN:
        return None
    
    try:
        response = rds_client.execute_statement(
            resourceArn=RDS_CLUSTER_ARN,
            secretArn=RDS_SECRET_ARN,
            database='banking',
            sql='SELECT current_balance FROM customer_accounts WHERE account_no = :account_no',
            parameters=[
                {'name': 'account_no', 'value': {'stringValue': account_no}}
            ]
        )
        
        if response['records']:
            balance_value = response['records'][0][0]
            if 'doubleValue' in balance_value:
                return Decimal(str(balance_value['doubleValue']))
        
        return None
        
    except Exception as e:
        logger.error(f"Error getting RDS balance for {account_no}: {e}")
        return None

def get_recent_audit_records(reference_date: str) -> List[Dict[str, Any]]:
    """Get recent audit records from DynamoDB"""
    
    audit_table = dynamodb.Table('interest-audit')
    
    try:
        # Query audit records for the reference date
        response = audit_table.scan(
            FilterExpression='processing_date = :date',
            ExpressionAttributeValues={
                ':date': reference_date
            }
        )
        
        return response.get('Items', [])
        
    except ClientError as e:
        logger.error(f"Error reading audit table: {e}")
        return []

def generate_validation_report(validation_results: Dict[str, Any]) -> str:
    """Generate validation report and upload to S3"""
    
    if not VALIDATION_BUCKET:
        return ""
    
    try:
        report_content = format_validation_report(validation_results)
        
        report_key = f"validation-reports/{validation_results['reference_date']}/{validation_results['validation_type']}-{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}.txt"
        
        s3.put_object(
            Bucket=VALIDATION_BUCKET,
            Key=report_key,
            Body=report_content,
            ContentType='text/plain'
        )
        
        report_url = f"s3://{VALIDATION_BUCKET}/{report_key}"
        logger.info(f"Validation report generated: {report_url}")
        
        return report_url
        
    except Exception as e:
        logger.error(f"Error generating validation report: {e}")
        return ""

def format_validation_report(validation_results: Dict[str, Any]) -> str:
    """Format validation results as text report"""
    
    lines = []
    lines.append("=" * 80)
    lines.append("DATA VALIDATION REPORT")
    lines.append("=" * 80)
    lines.append(f"Validation Type: {validation_results['validation_type']}")
    lines.append(f"Reference Date: {validation_results['reference_date']}")
    lines.append(f"Validation Timestamp: {validation_results['validation_timestamp']}")
    lines.append("")
    
    # Summary
    summary = validation_results['summary']
    lines.append("SUMMARY")
    lines.append("-" * 40)
    lines.append(f"Total Accounts: {summary['total_accounts']}")
    lines.append(f"Valid Accounts: {summary['valid_accounts']}")
    lines.append(f"Invalid Accounts: {summary['invalid_accounts']}")
    lines.append(f"Total Balance: ${summary['total_balance']:,.2f}")
    lines.append(f"Accounts with Issues: {summary['accounts_with_issues']}")
    lines.append("")
    
    # Validation Errors
    if validation_results['validation_errors']:
        lines.append("VALIDATION ERRORS")
        lines.append("-" * 40)
        for error in validation_results['validation_errors']:
            lines.append(f"Account: {error.get('account_no', 'N/A')}")
            lines.append(f"Error Type: {error['error_type']}")
            lines.append(f"Message: {error['error_message']}")
            lines.append("")
    
    # Business Rule Violations
    if validation_results['business_rule_violations']:
        lines.append("BUSINESS RULE VIOLATIONS")
        lines.append("-" * 40)
        for violation in validation_results['business_rule_violations']:
            lines.append(f"Account: {violation['account_no']}")
            lines.append(f"Violation: {violation['violation_type']}")
            lines.append(f"Message: {violation['message']}")
            if 'current_value' in violation:
                lines.append(f"Value: {violation['current_value']}")
            lines.append("")
    
    # Data Quality Issues
    if validation_results['data_quality_issues']:
        lines.append("DATA QUALITY ISSUES")
        lines.append("-" * 40)
        for issue in validation_results['data_quality_issues']:
            lines.append(f"Account: {issue['account_no']}")
            lines.append(f"Issue: {issue['issue_type']}")
            lines.append(f"Message: {issue['message']}")
            lines.append("")
    
    return "\n".join(lines)

def send_validation_alert(validation_results: Dict[str, Any]) -> None:
    """Send validation alert via SNS"""
    
    if not SNS_TOPIC_ARN:
        return
    
    try:
        error_count = len(validation_results['validation_errors'])
        violation_count = len(validation_results['business_rule_violations'])
        
        subject = f"Data Validation Alert - {validation_results['validation_type']}"
        
        message = f"""
Data validation has detected issues that require attention.

Validation Type: {validation_results['validation_type']}
Reference Date: {validation_results['reference_date']}

Issues Found:
- Validation Errors: {error_count}
- Business Rule Violations: {violation_count}

Please review the validation report for detailed information.
        """
        
        sns.publish(
            TopicArn=SNS_TOPIC_ARN,
            Subject=subject,
            Message=message.strip()
        )
        
    except Exception as e:
        logger.error(f"Failed to send validation alert: {e}")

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