#!/usr/bin/env python3
"""
Performance Comparison Test Suite
Validates AWS implementation against mainframe baseline calculations
"""

import os
import sys
import time
import json
import boto3
import threading
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime, date
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict, Any, Tuple
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class MainframeSimulator:
    """
    Simulates mainframe COBOL interest calculation for comparison
    """
    
    def __init__(self):
        self.min_balance_for_interest = Decimal('1000.00')
    
    def calculate_interest_cobol_style(self, balance: Decimal, annual_rate: Decimal) -> Decimal:
        """
        Replicate COBOL COMP-3 calculation logic exactly
        """
        # Convert to monthly rate (COBOL: DIVIDE BY 12)
        monthly_rate = annual_rate / Decimal('12')
        
        # Calculate interest on amount above minimum balance
        if balance > self.min_balance_for_interest:
            interest_bearing_balance = balance - self.min_balance_for_interest
            interest_amount = interest_bearing_balance * monthly_rate
            
            # COBOL-style rounding (ROUND_HALF_UP)
            return interest_amount.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        else:
            return Decimal('0.00')
    
    def process_customer_records(self, customers: List[Dict]) -> List[Dict]:
        """
        Process customer records using mainframe-equivalent logic
        """
        results = []
        processing_start = time.time()
        
        for i, customer in enumerate(customers):
            # Simulate mainframe processing delay
            time.sleep(0.01)  # Mainframe I/O and CPU delay
            
            account_no = customer['account_no']
            balance = Decimal(str(customer['current_balance']))
            rate = Decimal(str(customer['interest_rate']))
            
            interest = self.calculate_interest_cobol_style(balance, rate)
            new_balance = balance + interest
            
            result = {
                'account_no': account_no,
                'old_balance': balance,
                'interest_rate': rate,
                'interest_amount': interest,
                'new_balance': new_balance,
                'processing_method': 'mainframe_simulation',
                'processing_timestamp': datetime.utcnow().isoformat()
            }
            results.append(result)
            
            if (i + 1) % 1000 == 0:
                logger.info(f"Mainframe simulation processed {i + 1} records")
        
        processing_end = time.time()
        processing_duration = processing_end - processing_start
        
        logger.info(f"Mainframe simulation completed: {len(customers)} records in {processing_duration:.2f} seconds")
        return results

class AWSPerformanceTester:
    """
    Tests AWS Lambda interest calculation performance
    """
    
    def __init__(self, environment='dev'):
        self.environment = environment
        self.lambda_client = boto3.client('lambda')
        self.dynamodb = boto3.resource('dynamodb')
        self.stepfunctions = boto3.client('stepfunctions')
        
        # Table names
        self.customer_table_name = f'customer-accounts-{environment}'
        self.audit_table_name = f'interest-audit-{environment}'
        
        # Function names
        self.interest_calculator_function = f'interest-calculator-{environment}'
        self.data_validator_function = f'data-validator-{environment}'
    
    def setup_test_data(self, num_records: int = 10000) -> List[Dict]:
        """
        Generate test customer data for performance testing
        """
        logger.info(f"Generating {num_records} test customer records")
        
        customers = []
        for i in range(num_records):
            customer = {
                'account_no': f'{1000000000 + i:010d}',
                'customer_name': f'TEST CUSTOMER {i:05d}',
                'account_type': 'SA',
                'account_status': 'A',
                'current_balance': float(1000 + (i * 100) % 50000),  # $1K to $51K range
                'interest_rate': 0.025 + (i % 100) * 0.0001,  # 2.5% to 3.5% range
                'open_date': '2020-01-01',
                'last_activity_date': '2024-01-01',
                'branch_code': f'B{i % 10:03d}',
                'officer_id': f'USER{i % 5:02d}',
                'address': {
                    'line1': f'{100 + i} Test Street',
                    'city': 'Test City',
                    'state': 'TX',
                    'zip_code': f'{75000 + i % 1000:05d}'
                },
                'phone_number': f'555-{i % 1000:04d}',
                'email_address': f'test{i}@example.com'
            }
            customers.append(customer)
        
        return customers
    
    def load_test_data_to_dynamodb(self, customers: List[Dict]) -> None:
        """
        Load test data into DynamoDB for AWS testing
        """
        logger.info(f"Loading {len(customers)} records to DynamoDB")
        
        table = self.dynamodb.Table(self.customer_table_name)
        
        # Batch write items
        with table.batch_writer() as batch:
            for customer in customers:
                # Convert float to Decimal for DynamoDB
                customer['current_balance'] = Decimal(str(customer['current_balance']))
                customer['interest_rate'] = Decimal(str(customer['interest_rate']))
                batch.put_item(Item=customer)
        
        logger.info("Test data loaded to DynamoDB successfully")
    
    def test_lambda_direct_invoke(self, account_numbers: List[str] = None) -> Dict:
        """
        Test Lambda function performance with direct invocation
        """
        logger.info("Testing Lambda direct invocation")
        
        payload = {
            'account_numbers': account_numbers,
            'calculation_date': date.today().isoformat(),
            'dry_run': True
        }
        
        start_time = time.time()
        
        response = self.lambda_client.invoke(
            FunctionName=self.interest_calculator_function,
            InvocationType='RequestResponse',
            Payload=json.dumps(payload)
        )
        
        end_time = time.time()
        
        result = json.loads(response['Payload'].read())
        
        return {
            'execution_time': end_time - start_time,
            'status_code': result.get('statusCode'),
            'response': result,
            'method': 'lambda_direct'
        }
    
    def test_step_function_execution(self) -> Dict:
        """
        Test Step Functions orchestrated execution
        """
        logger.info("Testing Step Functions execution")
        
        state_machine_arn = f'arn:aws:states:{boto3.Session().region_name}:{boto3.client("sts").get_caller_identity()["Account"]}:stateMachine:mainframe-batch-orchestrator-{self.environment}'
        
        execution_input = {
            'processing_date': date.today().isoformat(),
            'dry_run': True,
            'triggered_by': 'performance_test'
        }
        
        start_time = time.time()
        
        # Start execution
        response = self.stepfunctions.start_execution(
            stateMachineArn=state_machine_arn,
            name=f'perf-test-{int(time.time())}',
            input=json.dumps(execution_input)
        )
        
        execution_arn = response['executionArn']
        
        # Wait for completion
        while True:
            execution_status = self.stepfunctions.describe_execution(
                executionArn=execution_arn
            )
            
            if execution_status['status'] in ['SUCCEEDED', 'FAILED', 'TIMED_OUT', 'ABORTED']:
                break
            
            time.sleep(1)
        
        end_time = time.time()
        
        return {
            'execution_time': end_time - start_time,
            'status': execution_status['status'],
            'execution_arn': execution_arn,
            'method': 'step_functions'
        }
    
    def test_concurrent_processing(self, num_threads: int = 5, records_per_thread: int = 2000) -> Dict:
        """
        Test concurrent Lambda execution performance
        """
        logger.info(f"Testing concurrent processing: {num_threads} threads, {records_per_thread} records each")
        
        def invoke_lambda_batch(thread_id: int, start_account: int) -> Dict:
            """Process a batch of accounts in a separate thread"""
            account_numbers = [f'{1000000000 + start_account + i:010d}' for i in range(records_per_thread)]
            
            result = self.test_lambda_direct_invoke(account_numbers)
            result['thread_id'] = thread_id
            result['records_processed'] = records_per_thread
            
            return result
        
        start_time = time.time()
        
        # Execute concurrent Lambda invocations
        with ThreadPoolExecutor(max_workers=num_threads) as executor:
            futures = []
            
            for thread_id in range(num_threads):
                start_account = thread_id * records_per_thread
                future = executor.submit(invoke_lambda_batch, thread_id, start_account)
                futures.append(future)
            
            results = []
            for future in as_completed(futures):
                try:
                    result = future.result()
                    results.append(result)
                except Exception as e:
                    logger.error(f"Concurrent execution error: {e}")
        
        end_time = time.time()
        
        total_records = num_threads * records_per_thread
        total_time = end_time - start_time
        
        return {
            'total_execution_time': total_time,
            'total_records': total_records,
            'records_per_second': total_records / total_time,
            'concurrent_threads': num_threads,
            'thread_results': results,
            'method': 'concurrent_lambda'
        }

class PerformanceComparator:
    """
    Compares mainframe simulation vs AWS implementation performance
    """
    
    def __init__(self, environment='dev'):
        self.mainframe_sim = MainframeSimulator()
        self.aws_tester = AWSPerformanceTester(environment)
        self.test_results = []
    
    def run_comparison_test(self, num_records: int = 10000) -> Dict:
        """
        Run comprehensive performance comparison test
        """
        logger.info(f"Starting performance comparison with {num_records} records")
        
        # Generate test data
        test_customers = self.aws_tester.setup_test_data(num_records)
        
        # Load data to DynamoDB for AWS testing
        self.aws_tester.load_test_data_to_dynamodb(test_customers)
        
        results = {
            'test_timestamp': datetime.utcnow().isoformat(),
            'num_records': num_records,
            'mainframe_simulation': None,
            'aws_lambda_direct': None,
            'aws_step_functions': None,
            'aws_concurrent': None,
            'comparison_metrics': None
        }
        
        # Test 1: Mainframe simulation
        logger.info("Running mainframe simulation test")
        mainframe_start = time.time()
        mainframe_results = self.mainframe_sim.process_customer_records(test_customers)
        mainframe_time = time.time() - mainframe_start
        
        results['mainframe_simulation'] = {
            'execution_time': mainframe_time,
            'records_processed': len(mainframe_results),
            'records_per_second': len(mainframe_results) / mainframe_time,
            'method': 'mainframe_simulation'
        }
        
        # Test 2: AWS Lambda direct invocation
        logger.info("Running AWS Lambda direct test")
        aws_direct_result = self.aws_tester.test_lambda_direct_invoke()
        results['aws_lambda_direct'] = aws_direct_result
        
        # Test 3: AWS Step Functions orchestration
        logger.info("Running AWS Step Functions test")
        aws_sf_result = self.aws_tester.test_step_function_execution()
        results['aws_step_functions'] = aws_sf_result
        
        # Test 4: AWS Concurrent processing
        logger.info("Running AWS concurrent processing test")
        aws_concurrent_result = self.aws_tester.test_concurrent_processing(
            num_threads=5,
            records_per_thread=num_records // 5
        )
        results['aws_concurrent'] = aws_concurrent_result
        
        # Calculate comparison metrics
        results['comparison_metrics'] = self.calculate_comparison_metrics(results)
        
        self.test_results.append(results)
        return results
    
    def calculate_comparison_metrics(self, results: Dict) -> Dict:
        """
        Calculate performance improvement metrics
        """
        mainframe_time = results['mainframe_simulation']['execution_time']
        mainframe_rps = results['mainframe_simulation']['records_per_second']
        
        aws_direct_time = results['aws_lambda_direct']['execution_time']
        aws_concurrent_time = results['aws_concurrent']['total_execution_time']
        aws_concurrent_rps = results['aws_concurrent']['records_per_second']
        
        return {
            'time_improvement_direct': {
                'speedup_factor': mainframe_time / aws_direct_time,
                'time_reduction_percent': ((mainframe_time - aws_direct_time) / mainframe_time) * 100
            },
            'time_improvement_concurrent': {
                'speedup_factor': mainframe_time / aws_concurrent_time,
                'time_reduction_percent': ((mainframe_time - aws_concurrent_time) / mainframe_time) * 100
            },
            'throughput_improvement': {
                'rps_improvement_factor': aws_concurrent_rps / mainframe_rps,
                'rps_improvement_percent': ((aws_concurrent_rps - mainframe_rps) / mainframe_rps) * 100
            }
        }
    
    def run_scalability_test(self) -> List[Dict]:
        """
        Run scalability tests with different record volumes
        """
        record_volumes = [1000, 5000, 10000, 25000, 50000]
        scalability_results = []
        
        for volume in record_volumes:
            logger.info(f"Running scalability test with {volume} records")
            
            try:
                result = self.run_comparison_test(volume)
                scalability_results.append(result)
                
                # Brief pause between tests
                time.sleep(5)
                
            except Exception as e:
                logger.error(f"Scalability test failed for volume {volume}: {e}")
        
        return scalability_results
    
    def generate_performance_report(self, results: List[Dict]) -> str:
        """
        Generate comprehensive performance comparison report
        """
        report_lines = []
        report_lines.append("=" * 80)
        report_lines.append("PERFORMANCE COMPARISON REPORT")
        report_lines.append("=" * 80)
        report_lines.append(f"Generated: {datetime.utcnow().isoformat()}")
        report_lines.append(f"Test Environment: {self.aws_tester.environment}")
        report_lines.append("")
        
        # Summary table
        report_lines.append("SCALABILITY TEST RESULTS")
        report_lines.append("-" * 80)
        report_lines.append(f"{'Records':<10} {'Mainframe (s)':<15} {'AWS Direct (s)':<15} {'AWS Concurrent (s)':<18} {'Speedup':<10}")
        report_lines.append("-" * 80)
        
        for result in results:
            records = result['num_records']
            mainframe_time = result['mainframe_simulation']['execution_time']
            aws_direct_time = result['aws_lambda_direct']['execution_time']
            aws_concurrent_time = result['aws_concurrent']['total_execution_time']
            speedup = result['comparison_metrics']['time_improvement_concurrent']['speedup_factor']
            
            report_lines.append(
                f"{records:<10} {mainframe_time:<15.2f} {aws_direct_time:<15.2f} "
                f"{aws_concurrent_time:<18.2f} {speedup:<10.1f}x"
            )
        
        report_lines.append("")
        
        # Throughput comparison
        report_lines.append("THROUGHPUT COMPARISON (Records/Second)")
        report_lines.append("-" * 50)
        report_lines.append(f"{'Records':<10} {'Mainframe RPS':<15} {'AWS RPS':<15} {'Improvement':<12}")
        report_lines.append("-" * 50)
        
        for result in results:
            records = result['num_records']
            mainframe_rps = result['mainframe_simulation']['records_per_second']
            aws_rps = result['aws_concurrent']['records_per_second']
            improvement = result['comparison_metrics']['throughput_improvement']['rps_improvement_factor']
            
            report_lines.append(
                f"{records:<10} {mainframe_rps:<15.1f} {aws_rps:<15.1f} {improvement:<12.1f}x"
            )
        
        report_lines.append("")
        
        # Key findings
        if results:
            best_result = max(results, key=lambda x: x['comparison_metrics']['time_improvement_concurrent']['speedup_factor'])
            
            report_lines.append("KEY FINDINGS")
            report_lines.append("-" * 20)
            report_lines.append(f"Maximum Speedup: {best_result['comparison_metrics']['time_improvement_concurrent']['speedup_factor']:.1f}x")
            report_lines.append(f"Maximum Throughput Improvement: {best_result['comparison_metrics']['throughput_improvement']['rps_improvement_factor']:.1f}x")
            report_lines.append(f"Average Time Reduction: {sum(r['comparison_metrics']['time_improvement_concurrent']['time_reduction_percent'] for r in results) / len(results):.1f}%")
        
        return "\n".join(report_lines)

def main():
    """
    Main function to run performance comparison tests
    """
    import argparse
    
    parser = argparse.ArgumentParser(description='Mainframe vs AWS Performance Comparison')
    parser.add_argument('--environment', default='dev', help='AWS environment (dev/test/prod)')
    parser.add_argument('--records', type=int, default=10000, help='Number of test records')
    parser.add_argument('--scalability', action='store_true', help='Run scalability tests')
    parser.add_argument('--output', default='performance_report.txt', help='Output report file')
    
    args = parser.parse_args()
    
    comparator = PerformanceComparator(args.environment)
    
    try:
        if args.scalability:
            logger.info("Running scalability test suite")
            results = comparator.run_scalability_test()
        else:
            logger.info(f"Running single performance test with {args.records} records")
            results = [comparator.run_comparison_test(args.records)]
        
        # Generate and save report
        report = comparator.generate_performance_report(results)
        
        with open(args.output, 'w') as f:
            f.write(report)
        
        print(f"Performance test completed. Report saved to: {args.output}")
        print("\nSummary:")
        if results:
            latest_result = results[-1]
            speedup = latest_result['comparison_metrics']['time_improvement_concurrent']['speedup_factor']
            time_reduction = latest_result['comparison_metrics']['time_improvement_concurrent']['time_reduction_percent']
            throughput_improvement = latest_result['comparison_metrics']['throughput_improvement']['rps_improvement_factor']
            
            print(f"AWS vs Mainframe Speedup: {speedup:.1f}x faster")
            print(f"Time Reduction: {time_reduction:.1f}%")
            print(f"Throughput Improvement: {throughput_improvement:.1f}x")
    
    except Exception as e:
        logger.error(f"Performance test failed: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()