       IDENTIFICATION DIVISION.
       PROGRAM-ID. INTCALC.
       AUTHOR. MODERNIZATION-DEMO.
       DATE-WRITTEN. 2024.
       DATE-COMPILED.
      *
      * PROGRAM: INTEREST CALCULATION BATCH JOB
      * PURPOSE: CALCULATE MONTHLY INTEREST FOR CUSTOMER ACCOUNTS
      * INPUT:   CUSTOMER MASTER FILE (VSAM)
      * OUTPUT:  UPDATED ACCOUNT BALANCES (DB2)
      *
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT CUSTOMER-FILE
               ASSIGN TO CUSTFILE
               ORGANIZATION IS INDEXED
               ACCESS MODE IS SEQUENTIAL
               RECORD KEY IS CUST-ACCOUNT-NO
               FILE STATUS IS WS-FILE-STATUS.
           
           SELECT INTEREST-REPORT
               ASSIGN TO INTRPT
               ORGANIZATION IS SEQUENTIAL.

       DATA DIVISION.
       FILE SECTION.
       FD  CUSTOMER-FILE.
       01  CUSTOMER-RECORD.
           COPY CUSTOMER.

       FD  INTEREST-REPORT
           BLOCK CONTAINS 0 RECORDS
           RECORDING MODE IS F
           RECORD CONTAINS 132 CHARACTERS.
       01  REPORT-LINE                 PIC X(132).

       WORKING-STORAGE SECTION.
       01  WS-FILE-STATUS              PIC XX.
           88  WS-FILE-OK              VALUE '00'.
           88  WS-EOF                  VALUE '10'.
           
       01  WS-COUNTERS.
           05  WS-RECORDS-READ         PIC 9(7) COMP-3.
           05  WS-RECORDS-PROCESSED    PIC 9(7) COMP-3.
           05  WS-RECORDS-UPDATED      PIC 9(7) COMP-3.
           05  WS-ERRORS               PIC 9(5) COMP-3.

       01  WS-INTEREST-CALC.
           05  WS-CURRENT-BALANCE      PIC 9(11)V99 COMP-3.
           05  WS-INTEREST-RATE        PIC 9V9(4) COMP-3.
           05  WS-MONTHLY-RATE         PIC 9V9(6) COMP-3.
           05  WS-INTEREST-AMOUNT      PIC 9(9)V99 COMP-3.
           05  WS-NEW-BALANCE          PIC 9(11)V99 COMP-3.
           05  WS-MIN-BALANCE          PIC 9(9)V99 VALUE 1000.00.

       01  WS-DATE-FIELDS.
           05  WS-CURRENT-DATE.
               10  WS-CURR-YEAR        PIC 9(4).
               10  WS-CURR-MONTH       PIC 9(2).
               10  WS-CURR-DAY         PIC 9(2).
           05  WS-PROCESS-DATE         PIC X(10).

       01  WS-REPORT-HEADERS.
           05  WS-HEADER-1.
               10  FILLER              PIC X(50) 
                   VALUE 'MONTHLY INTEREST CALCULATION REPORT'.
               10  FILLER              PIC X(20) VALUE SPACES.
               10  FILLER              PIC X(10) VALUE 'DATE: '.
               10  WS-RPT-DATE         PIC X(10).
               10  FILLER              PIC X(42) VALUE SPACES.
           
           05  WS-HEADER-2.
               10  FILLER              PIC X(10) VALUE 'ACCOUNT'.
               10  FILLER              PIC X(2)  VALUE SPACES.
               10  FILLER              PIC X(15) VALUE 'CUSTOMER NAME'.
               10  FILLER              PIC X(5)  VALUE SPACES.
               10  FILLER              PIC X(12) VALUE 'OLD BALANCE'.
               10  FILLER              PIC X(3)  VALUE SPACES.
               10  FILLER              PIC X(8)  VALUE 'RATE %'.
               10  FILLER              PIC X(3)  VALUE SPACES.
               10  FILLER              PIC X(12) VALUE 'INTEREST'.
               10  FILLER              PIC X(3)  VALUE SPACES.
               10  FILLER              PIC X(12) VALUE 'NEW BALANCE'.
               10  FILLER              PIC X(47) VALUE SPACES.

       01  WS-DETAIL-LINE.
           05  WS-DTL-ACCOUNT          PIC X(10).
           05  FILLER                  PIC X(2)  VALUE SPACES.
           05  WS-DTL-NAME             PIC X(15).
           05  FILLER                  PIC X(5)  VALUE SPACES.
           05  WS-DTL-OLD-BAL          PIC ZZZ,ZZZ,ZZ9.99.
           05  FILLER                  PIC X(3)  VALUE SPACES.
           05  WS-DTL-RATE             PIC Z9.9999.
           05  FILLER                  PIC X(3)  VALUE SPACES.
           05  WS-DTL-INTEREST         PIC ZZZ,ZZ9.99.
           05  FILLER                  PIC X(3)  VALUE SPACES.
           05  WS-DTL-NEW-BAL          PIC ZZZ,ZZZ,ZZ9.99.
           05  FILLER                  PIC X(47) VALUE SPACES.

       01  WS-SUMMARY-LINE.
           05  FILLER                  PIC X(20) 
               VALUE 'PROCESSING SUMMARY:'.
           05  FILLER                  PIC X(112) VALUE SPACES.

       EXEC SQL INCLUDE SQLCA END-EXEC.

       EXEC SQL DECLARE CUSTOMER_TABLE TABLE
           ( ACCOUNT_NO        CHAR(10) NOT NULL,
             CUSTOMER_NAME     CHAR(30),
             ACCOUNT_TYPE      CHAR(2),
             CURRENT_BALANCE   DECIMAL(13,2),
             INTEREST_RATE     DECIMAL(5,4),
             LAST_UPDATE_DATE  DATE,
             STATUS            CHAR(1)
           ) END-EXEC.

       PROCEDURE DIVISION.
       0000-MAIN-PROCESS.
           PERFORM 1000-INITIALIZE
           PERFORM 2000-PROCESS-CUSTOMERS 
               UNTIL WS-EOF
           PERFORM 3000-FINALIZE
           STOP RUN.

       1000-INITIALIZE.
           INITIALIZE WS-COUNTERS
           MOVE FUNCTION CURRENT-DATE TO WS-CURRENT-DATE
           STRING WS-CURR-MONTH '/' WS-CURR-DAY '/' WS-CURR-YEAR
               DELIMITED BY SIZE INTO WS-PROCESS-DATE
           MOVE WS-PROCESS-DATE TO WS-RPT-DATE
           
           OPEN INPUT  CUSTOMER-FILE
           OPEN OUTPUT INTEREST-REPORT
           
           IF NOT WS-FILE-OK
               DISPLAY 'ERROR OPENING CUSTOMER FILE: ' WS-FILE-STATUS
               STOP RUN
           END-IF
           
           PERFORM 1100-WRITE-HEADERS
           PERFORM 1200-READ-CUSTOMER.

       1100-WRITE-HEADERS.
           WRITE REPORT-LINE FROM WS-HEADER-1 AFTER ADVANCING PAGE
           WRITE REPORT-LINE FROM SPACES AFTER ADVANCING 2 LINES
           WRITE REPORT-LINE FROM WS-HEADER-2 AFTER ADVANCING 1 LINE
           MOVE ALL '-' TO REPORT-LINE
           WRITE REPORT-LINE AFTER ADVANCING 1 LINE.

       1200-READ-CUSTOMER.
           READ CUSTOMER-FILE
           EVALUATE WS-FILE-STATUS
               WHEN '00'
                   ADD 1 TO WS-RECORDS-READ
               WHEN '10'
                   SET WS-EOF TO TRUE
               WHEN OTHER
                   DISPLAY 'ERROR READING CUSTOMER FILE: ' WS-FILE-STATUS
                   ADD 1 TO WS-ERRORS
           END-EVALUATE.

       2000-PROCESS-CUSTOMERS.
           IF CUST-STATUS = 'A' AND CUST-ACCOUNT-TYPE = 'SA'
               PERFORM 2100-CALCULATE-INTEREST
               PERFORM 2200-UPDATE-DATABASE
               PERFORM 2300-WRITE-DETAIL-LINE
               ADD 1 TO WS-RECORDS-PROCESSED
           END-IF
           
           PERFORM 1200-READ-CUSTOMER.

       2100-CALCULATE-INTEREST.
      * Calculate monthly interest for savings accounts
           MOVE CUST-CURRENT-BALANCE TO WS-CURRENT-BALANCE
           MOVE CUST-INTEREST-RATE TO WS-INTEREST-RATE
           
      * Convert annual rate to monthly rate
           DIVIDE WS-INTEREST-RATE BY 12 GIVING WS-MONTHLY-RATE
           
      * Calculate interest only if balance exceeds minimum
           IF WS-CURRENT-BALANCE > WS-MIN-BALANCE
               COMPUTE WS-INTEREST-AMOUNT = 
                   (WS-CURRENT-BALANCE - WS-MIN-BALANCE) * 
                   WS-MONTHLY-RATE
               COMPUTE WS-NEW-BALANCE = 
                   WS-CURRENT-BALANCE + WS-INTEREST-AMOUNT
           ELSE
               MOVE ZERO TO WS-INTEREST-AMOUNT
               MOVE WS-CURRENT-BALANCE TO WS-NEW-BALANCE
           END-IF.

       2200-UPDATE-DATABASE.
           EXEC SQL
               UPDATE CUSTOMER_TABLE
               SET CURRENT_BALANCE = :WS-NEW-BALANCE,
                   LAST_UPDATE_DATE = CURRENT DATE
               WHERE ACCOUNT_NO = :CUST-ACCOUNT-NO
           END-EXEC
           
           IF SQLCODE = 0
               ADD 1 TO WS-RECORDS-UPDATED
           ELSE
               DISPLAY 'SQL ERROR: ' SQLCODE ' FOR ACCOUNT: ' 
                       CUST-ACCOUNT-NO
               ADD 1 TO WS-ERRORS
           END-IF.

       2300-WRITE-DETAIL-LINE.
           MOVE CUST-ACCOUNT-NO TO WS-DTL-ACCOUNT
           MOVE CUST-CUSTOMER-NAME TO WS-DTL-NAME
           MOVE WS-CURRENT-BALANCE TO WS-DTL-OLD-BAL
           MOVE WS-INTEREST-RATE TO WS-DTL-RATE
           MOVE WS-INTEREST-AMOUNT TO WS-DTL-INTEREST
           MOVE WS-NEW-BALANCE TO WS-DTL-NEW-BAL
           
           WRITE REPORT-LINE FROM WS-DETAIL-LINE 
               AFTER ADVANCING 1 LINE.

       3000-FINALIZE.
           PERFORM 3100-WRITE-SUMMARY
           
           CLOSE CUSTOMER-FILE
           CLOSE INTEREST-REPORT
           
           DISPLAY 'INTEREST CALCULATION COMPLETED'
           DISPLAY 'RECORDS READ: ' WS-RECORDS-READ
           DISPLAY 'RECORDS PROCESSED: ' WS-RECORDS-PROCESSED  
           DISPLAY 'RECORDS UPDATED: ' WS-RECORDS-UPDATED
           DISPLAY 'ERRORS: ' WS-ERRORS.

       3100-WRITE-SUMMARY.
           WRITE REPORT-LINE FROM SPACES AFTER ADVANCING 3 LINES
           WRITE REPORT-LINE FROM WS-SUMMARY-LINE 
               AFTER ADVANCING 1 LINE
           
           STRING 'RECORDS READ: ' WS-RECORDS-READ 
               DELIMITED BY SIZE INTO REPORT-LINE
           WRITE REPORT-LINE AFTER ADVANCING 1 LINE
           
           STRING 'RECORDS PROCESSED: ' WS-RECORDS-PROCESSED
               DELIMITED BY SIZE INTO REPORT-LINE  
           WRITE REPORT-LINE AFTER ADVANCING 1 LINE
           
           STRING 'RECORDS UPDATED: ' WS-RECORDS-UPDATED
               DELIMITED BY SIZE INTO REPORT-LINE
           WRITE REPORT-LINE AFTER ADVANCING 1 LINE
           
           STRING 'ERRORS ENCOUNTERED: ' WS-ERRORS
               DELIMITED BY SIZE INTO REPORT-LINE
           WRITE REPORT-LINE AFTER ADVANCING 1 LINE.