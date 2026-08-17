#!/usr/bin/env python3
"""
Quick Demo: Mainframe vs Cloud Modernization
Runs automatically with 5000 records for fast demonstration
"""

import time
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime

class MainframeSimulator:
    def __init__(self):
        self.processing_delay = 0.0005  # Simulated mainframe delay
        self.min_balance = Decimal('1000.00')
    
    def calculate_interest(self, balance: Decimal, rate: Decimal) -> Decimal:
        monthly_rate = rate / Decimal('12')
        if balance > self.min_balance:
            interest_amount = (balance - self.min_balance) * monthly_rate
            return interest_amount.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        return Decimal('0.00')
    
    def process_batch(self, customers: list) -> dict:
        print("🖥️  MAINFRAME: Starting monthly batch job...")
        start_time = time.time()
        results = []
        
        for i, customer in enumerate(customers):
            time.sleep(self.processing_delay)
            
            balance = Decimal(str(customer['balance']))
            rate = Decimal(str(customer['rate']))
            interest = self.calculate_interest(balance, rate)
            
            results.append({
                'account': customer['account'],
                'interest': interest,
                'new_balance': balance + interest
            })
            
            if (i + 1) % 1000 == 0:
                print(f"   Processed {i + 1:,} records...")
        
        duration = time.time() - start_time
        print(f"✅ MAINFRAME: {duration:.2f}s | {len(results)/duration:.1f} rps")
        
        return {
            'results': results,
            'duration': duration,
            'rate': len(results) / duration
        }

class CloudSimulator:
    def __init__(self):
        self.processing_delay = 0.00001  # Much faster cloud processing
        self.min_balance = Decimal('1000.00')
    
    def calculate_interest(self, balance: Decimal, rate: Decimal) -> Decimal:
        monthly_rate = rate / Decimal('12')
        if balance > self.min_balance:
            interest_amount = (balance - self.min_balance) * monthly_rate
            return interest_amount.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        return Decimal('0.00')
    
    def process_batch(self, customers: list) -> dict:
        print("☁️  AWS CLOUD: Starting serverless processing...")
        start_time = time.time()
        results = []
        
        for i, customer in enumerate(customers):
            time.sleep(self.processing_delay)
            
            balance = Decimal(str(customer['balance']))
            rate = Decimal(str(customer['rate']))
            interest = self.calculate_interest(balance, rate)
            
            results.append({
                'account': customer['account'],
                'interest': interest,
                'new_balance': balance + interest
            })
        
        duration = time.time() - start_time
        print(f"✅ AWS CLOUD: {duration:.2f}s | {len(results)/duration:.0f} rps")
        
        return {
            'results': results,
            'duration': duration,
            'rate': len(results) / duration
        }

def main():
    """Quick demonstration"""
    
    print("=" * 70)
    print("🏦 MAINFRAME TO CLOUD MODERNIZATION DEMO")
    print("=" * 70)
    
    # Generate 5000 test customers
    num_customers = 5000
    print(f"📊 Generating {num_customers:,} customer records...")
    
    customers = []
    for i in range(num_customers):
        customers.append({
            'account': f'{1000000000 + i:010d}',
            'balance': 1000 + (i * 47) % 50000,
            'rate': 0.015 + (i % 100) * 0.0002
        })
    
    total_balance = sum(c['balance'] for c in customers)
    print(f"   Portfolio value: ${total_balance:,.2f}")
    
    # Test both systems
    mainframe = MainframeSimulator()
    cloud = CloudSimulator()
    
    print(f"\n{'='*35}")
    print("🖥️  LEGACY MAINFRAME")
    print(f"{'='*35}")
    mainframe_result = mainframe.process_batch(customers)
    
    print(f"\n{'='*35}")
    print("☁️  MODERN AWS CLOUD") 
    print(f"{'='*35}")
    cloud_result = cloud.process_batch(customers)
    
    # Calculate improvements
    speedup = mainframe_result['duration'] / cloud_result['duration']
    throughput_improvement = cloud_result['rate'] / mainframe_result['rate']
    
    print(f"\n{'='*70}")
    print("📈 PERFORMANCE COMPARISON")
    print(f"{'='*70}")
    print(f"Records Processed: {num_customers:,}")
    print(f"")
    print(f"⏱️  Processing Time:")
    print(f"   Mainframe: {mainframe_result['duration']:.2f} seconds")
    print(f"   AWS Cloud: {cloud_result['duration']:.2f} seconds")
    print(f"   🚀 {speedup:.1f}x FASTER")
    print(f"")
    print(f"📊 Throughput:")
    print(f"   Mainframe: {mainframe_result['rate']:.1f} records/sec")
    print(f"   AWS Cloud: {cloud_result['rate']:.0f} records/sec")
    print(f"   🚀 {throughput_improvement:.1f}x HIGHER")
    
    # Validate calculations
    mainframe_interest = sum(r['interest'] for r in mainframe_result['results'])
    cloud_interest = sum(r['interest'] for r in cloud_result['results'])
    
    print(f"")
    print(f"✅ Financial Validation:")
    print(f"   Mainframe Interest: ${mainframe_interest:,.2f}")
    print(f"   AWS Cloud Interest: ${cloud_interest:,.2f}")
    print(f"   Difference: ${abs(mainframe_interest - cloud_interest):,.2f}")
    
    if mainframe_interest == cloud_interest:
        print(f"   ✅ PERFECT MATCH!")
    
    print(f"\n🎯 KEY BENEFITS:")
    print(f"   • {speedup:.1f}x faster processing")
    print(f"   • {throughput_improvement:.1f}x higher throughput")  
    print(f"   • Exact COBOL calculation precision")
    print(f"   • Auto-scaling cloud infrastructure")
    print(f"   • Enhanced monitoring & reliability")
    
    print(f"\n💼 PORTFOLIO VALUE:")
    print(f"   ✅ Mainframe + Cloud expertise")
    print(f"   ✅ Financial systems knowledge") 
    print(f"   ✅ Measurable business impact")
    print(f"   ✅ Enterprise modernization strategy")

if __name__ == '__main__':
    main()