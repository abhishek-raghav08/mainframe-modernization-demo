# Data Mapping: Mainframe to AWS

## Overview
This document details the data transformation strategy for migrating from mainframe VSAM files and DB2 databases to AWS cloud-native storage solutions.

## Data Store Migration Map

### Customer Master Data

| Legacy System | Modern AWS | Migration Strategy |
|---------------|------------|-------------------|
| **VSAM KSDS** | **DynamoDB** | Direct migration with schema transformation |
| **DB2 Tables** | **Aurora PostgreSQL** | Schema migration with data type conversion |
| **Sequential Files** | **S3 + Lambda Triggers** | Event-driven processing model |

## Field-Level Mapping

### Customer Record Structure

#### COBOL Copybook → DynamoDB Schema

| COBOL Field | Type/Size | DynamoDB Attribute | Type | Notes |
|-------------|-----------|-------------------|------|-------|
| `CUST-ACCOUNT-NO` | PIC X(10) | `account_no` | String | Partition key |
| `CUST-CUSTOMER-NAME` | PIC X(30) | `customer_name` | String | Trimmed whitespace |
| `CUST-ADDR-LINE-1` | PIC X(35) | `address.line1` | String | Nested object |
| `CUST-ADDR-LINE-2` | PIC X(35) | `address.line2` | String | Nested object |
| `CUST-CITY` | PIC X(20) | `address.city` | String | Nested object |
| `CUST-STATE` | PIC X(2) | `address.state` | String | Nested object |
| `CUST-ZIP-CODE` | PIC X(10) | `address.zip_code` | String | Nested object |
| `CUST-PHONE-NUMBER` | PIC X(12) | `phone_number` | String | Formatted consistently |
| `CUST-EMAIL-ADDRESS` | PIC X(50) | `email_address` | String | Lowercase conversion |
| `CUST-ACCOUNT-TYPE` | PIC X(2) | `account_type` | String | Validated values |
| `CUST-CURRENT-BALANCE` | PIC 9(11)V99 COMP-3 | `current_balance` | Number | Decimal precision |
| `CUST-AVAILABLE-BALANCE` | PIC 9(11)V99 COMP-3 | `available_balance` | Number | Decimal precision |
| `CUST-INTEREST-RATE` | PIC 9V9(4) COMP-3 | `interest_rate` | Number | 4 decimal places |
| `CUST-OPEN-DATE` | PIC X(8) | `open_date` | String | ISO format: YYYY-MM-DD |
| `CUST-LAST-ACTIVITY-DATE` | PIC X(8) | `last_activity_date` | String | ISO format: YYYY-MM-DD |
| `CUST-STATUS` | PIC X(1) | `account_status` | String | A=Active, I=Inactive, C=Closed |
| `CUST-CREDIT-RATING` | PIC X(1) | `credit_rating` | String | A-D scale maintained |
| `CUST-OVERDRAFT-LIMIT` | PIC 9(7)V99 COMP-3 | `overdraft_limit` | Number | Decimal precision |
| `CUST-MONTHLY-FEE` | PIC 9(5)V99 COMP-3 | `monthly_fee` | Number | Decimal precision |
| `CUST-YTD-INTEREST` | PIC 9(9)V99 COMP-3 | `ytd_interest` | Number | Decimal precision |
| `CUST-YTD-FEES` | PIC 9(7)V99 COMP-3 | `ytd_fees` | Number | Decimal precision |
| `CUST-BRANCH-CODE` | PIC X(4) | `branch_code` | String | Branch reference |
| `CUST-OFFICER-ID` | PIC X(6) | `officer_id` | String | Account officer reference |

### DynamoDB Table Design

```json
{
  "TableName": "customer-accounts",
  "KeySchema": [
    {
      "AttributeName": "account_no",
      "KeyType": "HASH"
    }
  ],
  "AttributeDefinitions": [
    {
      "AttributeName": "account_no",
      "AttributeType": "S"
    },
    {
      "AttributeName": "account_type",
      "AttributeType": "S"
    },
    {
      "AttributeName": "branch_code",
      "AttributeType": "S"
    }
  ],
  "GlobalSecondaryIndexes": [
    {
      "IndexName": "AccountTypeIndex",
      "KeySchema": [
        {
          "AttributeName": "account_type",
          "KeyType": "HASH"
        }
      ]
    },
    {
      "IndexName": "BranchCodeIndex", 
      "KeySchema": [
        {
          "AttributeName": "branch_code",
          "KeyType": "HASH"
        }
      ]
    }
  ]
}
```

## Data Type Conversions

### Numeric Precision Handling

| COBOL Format | Legacy Precision | AWS Target | Precision Strategy |
|--------------|------------------|------------|--------------------|
| PIC 9(11)V99 COMP-3 | 13 digits, 2 decimal | Decimal(13,2) | Use Python `decimal.Decimal` |
| PIC 9V9(4) COMP-3 | 5 digits, 4 decimal | Decimal(5,4) | Maintain exact precision |
| PIC 9(7)V99 COMP-3 | 9 digits, 2 decimal | Decimal(9,2) | Standard currency format |

### Date Format Conversion

| Legacy Format | Example | Modern Format | Example | Conversion Logic |
|---------------|---------|---------------|---------|------------------|
| YYYYMMDD | 20241231 | YYYY-MM-DD | 2024-12-31 | Insert hyphens |
| MMDDYY | 123124 | YYYY-MM-DD | 2024-12-31 | Century calculation |
| Julian | 2024365 | YYYY-MM-DD | 2024-12-31 | Julian to Gregorian |

### Character Set Conversion

| Legacy Encoding | Modern Encoding | Conversion Method |
|-----------------|-----------------|-------------------|
| EBCDIC | UTF-8 | Automated conversion during migration |
| Fixed-length fields | Variable-length | Trim trailing spaces |
| COMP-3 packed decimal | JSON Number | Unpack and convert to decimal |

## Aurora PostgreSQL Schema

### Primary Tables

```sql
-- Customer accounts table (mirrors DynamoDB for reporting)
CREATE TABLE customer_accounts (
    account_no VARCHAR(10) PRIMARY KEY,
    customer_name VARCHAR(30) NOT NULL,
    account_type VARCHAR(2) NOT NULL,
    current_balance DECIMAL(13,2) NOT NULL DEFAULT 0.00,
    available_balance DECIMAL(13,2) NOT NULL DEFAULT 0.00,
    interest_rate DECIMAL(5,4) NOT NULL DEFAULT 0.0000,
    open_date DATE NOT NULL,
    last_activity_date DATE,
    account_status CHAR(1) NOT NULL DEFAULT 'A',
    credit_rating CHAR(1),
    overdraft_limit DECIMAL(9,2) DEFAULT 0.00,
    monthly_fee DECIMAL(7,2) DEFAULT 0.00,
    ytd_interest DECIMAL(11,2) DEFAULT 0.00,
    ytd_fees DECIMAL(9,2) DEFAULT 0.00,
    branch_code VARCHAR(4) NOT NULL,
    officer_id VARCHAR(6),
    last_update_date DATE DEFAULT CURRENT_DATE,
    created_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Address information (normalized)
CREATE TABLE customer_addresses (
    account_no VARCHAR(10) REFERENCES customer_accounts(account_no),
    address_type VARCHAR(10) DEFAULT 'PRIMARY',
    line1 VARCHAR(35),
    line2 VARCHAR(35),
    city VARCHAR(20),
    state VARCHAR(2),
    zip_code VARCHAR(10),
    created_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (account_no, address_type)
);

-- Audit trail for interest calculations
CREATE TABLE interest_calculation_audit (
    audit_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    processing_date DATE NOT NULL,
    account_no VARCHAR(10) NOT NULL,
    old_balance DECIMAL(13,2) NOT NULL,
    interest_rate DECIMAL(5,4) NOT NULL,
    interest_amount DECIMAL(11,2) NOT NULL,
    new_balance DECIMAL(13,2) NOT NULL,
    calculation_method VARCHAR(20) DEFAULT 'MONTHLY',
    processed_by VARCHAR(50) DEFAULT 'LAMBDA_FUNCTION',
    processing_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

## Migration Data Validation Rules

### Data Quality Checks

1. **Account Number Validation**
   - Format: 10-digit numeric string
   - No duplicates across systems
   - Valid check digit (if applicable)

2. **Balance Validation**
   - Non-negative values (except overdraft accounts)
   - Precision: 2 decimal places
   - Range: $0.00 to $99,999,999.99

3. **Interest Rate Validation**
   - Range: 0.0000% to 20.0000%
   - Precision: 4 decimal places
   - Business rules by account type

4. **Date Validation**
   - Open date <= Current date
   - Last activity date >= Open date
   - Future dates not allowed

### Cross-System Reconciliation

```python
# Example validation query
def validate_migration_data():
    """
    Cross-reference DynamoDB and Aurora data
    """
    dynamodb_count = get_dynamodb_record_count()
    aurora_count = get_aurora_record_count()
    
    if dynamodb_count != aurora_count:
        raise ValidationError(f"Record count mismatch: DDB={dynamodb_count}, RDS={aurora_count}")
    
    # Validate balance totals
    dynamodb_total = get_dynamodb_balance_total()
    aurora_total = get_aurora_balance_total()
    
    balance_diff = abs(dynamodb_total - aurora_total)
    if balance_diff > Decimal('0.01'):
        raise ValidationError(f"Balance total mismatch: ${balance_diff}")
```

## Performance Considerations

### Read Patterns

| Legacy Pattern | Modern Equivalent | Performance Impact |
|----------------|-------------------|-------------------|
| VSAM Sequential Read | DynamoDB Scan | Higher cost, pagination needed |
| VSAM Random Read | DynamoDB GetItem | Much faster, single-digit ms |
| DB2 SQL Query | Aurora PostgreSQL | Similar performance, better scaling |

### Write Patterns

| Legacy Pattern | Modern Equivalent | Performance Impact |
|----------------|-------------------|-------------------|
| VSAM Update in Place | DynamoDB UpdateItem | Similar performance |
| DB2 Batch Insert | Aurora Batch Operations | Better throughput |
| Sequential File Append | S3 PutObject | Much faster |

## Migration Tools and Scripts

### Data Export from Mainframe

```cobol
// COBOL program to export customer data
IDENTIFICATION DIVISION.
PROGRAM-ID. CUSTEXP.

PROCEDURE DIVISION.
    OPEN INPUT CUSTOMER-FILE
    OPEN OUTPUT EXPORT-FILE
    
    PERFORM UNTIL EOF
        READ CUSTOMER-FILE
        IF NOT EOF
            PERFORM CONVERT-TO-JSON
            WRITE EXPORT-RECORD FROM JSON-RECORD
        END-IF
    END-PERFORM
    
    CLOSE CUSTOMER-FILE
    CLOSE EXPORT-FILE.
```

### Data Import to AWS

```python
# Python script for DynamoDB import
import boto3
import json
from decimal import Decimal

def import_customer_data(file_path):
    dynamodb = boto3.resource('dynamodb')
    table = dynamodb.Table('customer-accounts')
    
    with open(file_path, 'r') as f:
        for line in f:
            customer = json.loads(line, parse_float=Decimal)
            
            # Transform legacy data format
            transformed_customer = transform_customer_record(customer)
            
            # Insert into DynamoDB
            table.put_item(Item=transformed_customer)

def transform_customer_record(legacy_record):
    """Transform legacy COBOL record to DynamoDB format"""
    return {
        'account_no': legacy_record['CUST_ACCOUNT_NO'].strip(),
        'customer_name': legacy_record['CUST_CUSTOMER_NAME'].strip(),
        'current_balance': Decimal(str(legacy_record['CUST_CURRENT_BALANCE'])),
        'interest_rate': Decimal(str(legacy_record['CUST_INTEREST_RATE'])),
        'account_type': legacy_record['CUST_ACCOUNT_TYPE'],
        'account_status': legacy_record['CUST_STATUS'],
        'open_date': convert_date(legacy_record['CUST_OPEN_DATE']),
        'address': {
            'line1': legacy_record['CUST_ADDR_LINE_1'].strip(),
            'line2': legacy_record['CUST_ADDR_LINE_2'].strip(),
            'city': legacy_record['CUST_CITY'].strip(),
            'state': legacy_record['CUST_STATE'],
            'zip_code': legacy_record['CUST_ZIP_CODE'].strip()
        }
    }
```

## Testing Strategy

### Data Migration Testing

1. **Unit Testing**: Field-level conversion accuracy
2. **Integration Testing**: End-to-end data flow validation  
3. **Volume Testing**: Full production dataset migration
4. **Reconciliation Testing**: Cross-system data integrity

### Validation Checkpoints

- [ ] All records migrated successfully
- [ ] Data types converted correctly
- [ ] Precision maintained for financial data
- [ ] Referential integrity preserved
- [ ] Performance benchmarks met
- [ ] Backup and recovery procedures tested