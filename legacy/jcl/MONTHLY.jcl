//MONTHLY  JOB  (ACCT),'MONTHLY INTEREST CALC',CLASS=A,
//             MSGCLASS=X,MSGLEVEL=(1,1),TIME=240,
//             NOTIFY=&SYSUID
//*
//* JOB: MONTHLY INTEREST CALCULATION BATCH JOB
//* DESCRIPTION: PROCESSES CUSTOMER ACCOUNTS FOR MONTHLY INTEREST
//* FREQUENCY: MONTHLY (LAST BUSINESS DAY)
//* ESTIMATED RUNTIME: 4 HOURS
//* DEPENDENCIES: CUSTOMER MASTER FILE UPDATE COMPLETE
//*
//*****************************************************************
//* STEP 1: BACKUP CUSTOMER MASTER FILE                          *
//*****************************************************************
//BACKUP   EXEC PGM=IDCAMS
//SYSPRINT DD  SYSOUT=*
//SYSIN    DD  *
  REPRO INFILE(CUSTMAST) -
        OUTFILE(CUSTBACK) -
        REPLACE
/*
//CUSTMAST DD  DSN=PROD.CUSTOMER.MASTER.FILE,DISP=SHR
//CUSTBACK DD  DSN=BACKUP.CUSTOMER.MASTER.&LYYMMDD,
//             DISP=(NEW,CATLG,DELETE),
//             SPACE=(CYL,(100,10),RLSE),
//             DCB=(RECFM=FB,LRECL=200,BLKSIZE=20000)
//*
//*****************************************************************
//* STEP 2: EXECUTE INTEREST CALCULATION PROGRAM                 *
//*****************************************************************
//INTCALC  EXEC PGM=INTCALC,
//             PARM='/',
//             COND=(0,NE,BACKUP)
//STEPLIB  DD  DSN=PROD.BATCH.LOADLIB,DISP=SHR
//CUSTFILE DD  DSN=PROD.CUSTOMER.MASTER.FILE,DISP=SHR
//INTRPT   DD  DSN=REPORTS.INTEREST.CALC.&LYYMMDD,
//             DISP=(NEW,CATLG,DELETE),
//             SPACE=(CYL,(5,1),RLSE),
//             DCB=(RECFM=FB,LRECL=132,BLKSIZE=13200)
//SYSOUT   DD  SYSOUT=*
//SYSUDUMP DD  SYSOUT=*
//SYSDBOUT DD  SYSOUT=*
//*
//* DB2 CONNECTION PARAMETERS
//DSNPLAN  DD  DSN=PROD.DB2.PLAN.LIBRARY(INTCALC),DISP=SHR
//*
//*****************************************************************
//* STEP 3: GENERATE CONTROL TOTALS REPORT                       *
//*****************************************************************
//TOTALS   EXEC PGM=CTRLTOT,
//             COND=(0,NE,INTCALC)
//STEPLIB  DD  DSN=PROD.BATCH.LOADLIB,DISP=SHR
//CUSTFILE DD  DSN=PROD.CUSTOMER.MASTER.FILE,DISP=SHR
//TOTLRPT  DD  DSN=REPORTS.CONTROL.TOTALS.&LYYMMDD,
//             DISP=(NEW,CATLG,DELETE),
//             SPACE=(CYL,(2,1),RLSE),
//             DCB=(RECFM=FB,LRECL=80,BLKSIZE=8000)
//SYSOUT   DD  SYSOUT=*
//*
//*****************************************************************
//* STEP 4: VALIDATE PROCESSING RESULTS                          *
//*****************************************************************
//VALIDATE EXEC PGM=VALPROC,
//             COND=(0,NE,TOTALS)
//STEPLIB  DD  DSN=PROD.BATCH.LOADLIB,DISP=SHR
//BEFFILE  DD  DSN=BACKUP.CUSTOMER.MASTER.&LYYMMDD,DISP=SHR
//AFTFILE  DD  DSN=PROD.CUSTOMER.MASTER.FILE,DISP=SHR
//VALRPT   DD  DSN=REPORTS.VALIDATION.&LYYMMDD,
//             DISP=(NEW,CATLG,DELETE),
//             SPACE=(CYL,(2,1),RLSE),
//             DCB=(RECFM=FB,LRECL=132,BLKSIZE=13200)
//SYSOUT   DD  SYSOUT=*
//*
//*****************************************************************
//* STEP 5: SEND EMAIL NOTIFICATIONS                             *
//*****************************************************************
//NOTIFY   EXEC PGM=SENDMAIL,
//             COND=(0,EQ)
//STEPLIB  DD  DSN=PROD.UTIL.LOADLIB,DISP=SHR
//MAILLIST DD  DSN=CONFIG.EMAIL.RECIPIENTS,DISP=SHR
//MAILMSG  DD  *
SUBJECT: Monthly Interest Calculation Completed Successfully
FROM: batch.jobs@mainframe.company.com
TO: operations@company.com, accounting@company.com

The monthly interest calculation batch job has completed successfully.

Processing Date: &LDATE
Job Name: &JOBNAME
Job Number: &JOBNUMBER

Please review the following reports:
- Interest Calculation Report: REPORTS.INTEREST.CALC.&LYYMMDD
- Control Totals Report: REPORTS.CONTROL.TOTALS.&LYYMMDD
- Validation Report: REPORTS.VALIDATION.&LYYMMDD

Next scheduled run: Last business day of next month

For questions contact: mainframe.support@company.com
/*
//SYSOUT   DD  SYSOUT=*
//*
//*****************************************************************
//* STEP 6: CLEANUP TEMPORARY FILES (ERROR STEP ONLY)            *
//*****************************************************************
//CLEANUP  EXEC PGM=IDCAMS,COND=(0,EQ)
//SYSPRINT DD  SYSOUT=*
//SYSIN    DD  *
  DELETE BACKUP.CUSTOMER.MASTER.&LYYMMDD PURGE
  DELETE REPORTS.INTEREST.CALC.&LYYMMDD PURGE
  DELETE REPORTS.CONTROL.TOTALS.&LYYMMDD PURGE
  DELETE REPORTS.VALIDATION.&LYYMMDD PURGE
  SET MAXCC = 0
/*
//*
//*****************************************************************
//* ERROR NOTIFICATION STEP                                       *
//*****************************************************************
//ERROR    EXEC PGM=SENDMAIL,COND=(0,NE)
//STEPLIB  DD  DSN=PROD.UTIL.LOADLIB,DISP=SHR
//MAILLIST DD  DSN=CONFIG.EMAIL.RECIPIENTS,DISP=SHR
//MAILMSG  DD  *
SUBJECT: URGENT: Monthly Interest Calculation Failed
FROM: batch.jobs@mainframe.company.com  
TO: operations@company.com, manager@company.com
PRIORITY: HIGH

*** URGENT ACTION REQUIRED ***

The monthly interest calculation batch job has FAILED.

Processing Date: &LDATE
Job Name: &JOBNAME
Job Number: &JOBNUMBER
Failed Step: Check job log for details

IMMEDIATE ACTION REQUIRED:
1. Review job log and SYSOUT datasets
2. Check system resources and DB2 availability  
3. Verify input file integrity
4. Contact mainframe support if issue persists

Customer accounts may not reflect current interest earnings.
Business impact assessment required.

Emergency Contact: mainframe.support@company.com (24/7)
/*
//SYSOUT   DD  SYSOUT=*
//*