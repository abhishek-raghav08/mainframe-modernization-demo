      *****************************************************************
      * CUSTOMER RECORD COPYBOOK                                      *
      * DESCRIPTION: CUSTOMER MASTER FILE RECORD LAYOUT              *
      * LENGTH: 200 BYTES                                            *
      *****************************************************************
       01  CUSTOMER-RECORD.
           05  CUST-ACCOUNT-NO         PIC X(10).
           05  CUST-CUSTOMER-NAME      PIC X(30).
           05  CUST-CUSTOMER-ADDRESS.
               10  CUST-ADDR-LINE-1    PIC X(35).
               10  CUST-ADDR-LINE-2    PIC X(35).
               10  CUST-CITY           PIC X(20).
               10  CUST-STATE          PIC X(2).
               10  CUST-ZIP-CODE       PIC X(10).
           05  CUST-PHONE-NUMBER       PIC X(12).
           05  CUST-EMAIL-ADDRESS      PIC X(50).
           05  CUST-ACCOUNT-TYPE       PIC X(2).
               88  SAVINGS-ACCOUNT     VALUE 'SA'.
               88  CHECKING-ACCOUNT    VALUE 'CA'. 
               88  MONEY-MARKET        VALUE 'MM'.
               88  CERTIFICATE-DEPOSIT VALUE 'CD'.
           05  CUST-CURRENT-BALANCE    PIC 9(11)V99 COMP-3.
           05  CUST-AVAILABLE-BALANCE  PIC 9(11)V99 COMP-3.
           05  CUST-INTEREST-RATE      PIC 9V9(4) COMP-3.
           05  CUST-OPEN-DATE          PIC X(8).
           05  CUST-LAST-ACTIVITY-DATE PIC X(8).
           05  CUST-STATUS             PIC X(1).
               88  ACTIVE-ACCOUNT      VALUE 'A'.
               88  INACTIVE-ACCOUNT    VALUE 'I'.
               88  CLOSED-ACCOUNT      VALUE 'C'.
               88  FROZEN-ACCOUNT      VALUE 'F'.
           05  CUST-CREDIT-RATING      PIC X(1).
               88  EXCELLENT-CREDIT    VALUE 'A'.
               88  GOOD-CREDIT         VALUE 'B'.
               88  FAIR-CREDIT         VALUE 'C'.
               88  POOR-CREDIT         VALUE 'D'.
           05  CUST-OVERDRAFT-LIMIT    PIC 9(7)V99 COMP-3.
           05  CUST-MONTHLY-FEE        PIC 9(5)V99 COMP-3.
           05  CUST-YTD-INTEREST       PIC 9(9)V99 COMP-3.
           05  CUST-YTD-FEES           PIC 9(7)V99 COMP-3.
           05  CUST-BRANCH-CODE        PIC X(4).
           05  CUST-OFFICER-ID         PIC X(6).
           05  FILLER                  PIC X(8).