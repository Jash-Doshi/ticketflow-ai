# CloudDesk Technical Support & SLA Policy

## API Rate Limits
Starter plans allow 60 API requests per minute. Pro plans allow 300 API requests per minute. Exceeding the limit returns HTTP 429 Too Many Requests with a Retry-After header indicating how many seconds to wait.

## File Uploads & Webhooks
Maximum file upload size is 25 MB on Starter and 100 MB on Pro. Supported webhook events include ticket.created, ticket.updated, and invoice.paid. Failed webhook deliveries are automatically retried up to 5 times with exponential backoff over 2 hours.

## Support Response SLAs
Standard support operates Monday to Friday, 9 AM to 6 PM UTC. First-response targets are within 24 business hours for Starter plans and within 4 business hours for Pro plans. Critical production outages (HTTP 5xx affecting all users) receive a 1-hour initial response on Pro plans.