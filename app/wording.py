"""Developer-facing wording shared by the browser UI and exported reports."""
STATUS={'Passed':'Passed','Failed':'Failed','Needs Review':'Check manually','Blocked':'Not tested','Skipped':'Skipped'}
TITLES={
<<<<<<< HEAD
 'Horizontal layout overflow':'Content width check',
=======
 'Horizontal layout overflow':'Content fits the screen',
>>>>>>> origin/main
 'Overlapping interactive controls':'Buttons or fields may overlap',
 'Viewport declaration':'Mobile screen settings',
 'Broken rendered image':'Image did not load',
 'Possibly blank page':'Page may be blank',
 'Form control accessible label':'Field needs a clear label',
 'Automated accessibility scan':'Accessibility checks',
 'Source and database model analysis':'Source code was not supplied',
 'API traffic inventory':'API requests captured',
 'API contract discovery':'API specification not found',
 'Observed response schema':'API response matches its specification',
 'Request blocked by observation policy':'Request was not sent safely',
 'Unhandled JavaScript exception':'JavaScript error in the page',
 'Server error response':'Server returned an error',
 'HTTP error observation':'Request returned an error status',
 'Direct TLS certificate validation':'HTTPS certificate check',
 'content-security-policy':'Browser security policy (CSP)',
 'x-content-type-options':'Content-type protection header',
 'referrer-policy':'Referrer privacy header',
 'Local inference completion':'Local AI summary could not finish',
 'Grounded analysis suggestions':'AI suggestions for review',
 'Strict-Transport-Security Header Not Set':'HTTPS-only protection header is missing',
 'X-Content-Type-Options Header Missing':'Content-type protection header is missing',
 'Re-examine Cache-control Directives':'Check how responses are cached',
 'Modern Web Application':'Application technology detected',
 'Timestamp Disclosure - Unix':'A timestamp is visible in a response',
 'CSP: Failure to Define Directive with No Fallback':'Browser security policy needs review',
 'Slow API observation':'API response was slow',
 'Authenticated browser continuation':'Login completed',
 'Authentication continuation':'Login could not be completed',
 'Response contract with references':'API specification uses unsupported references',
 'Mutating CRUD validation':'Create, edit and delete workflows were not run',
 'Cross-role and cross-user access testing':'Other user roles were not tested',
 'Native Android/iOS and full cross-browser coverage':'Other browsers and native apps were not tested',
}

def area(category):
    if category.startswith('Security') or category in ('Authorization',):return 'Security'
    if category.startswith('API') or category=='Network':return 'API calls'
    if category.startswith('Functional / Navigation') or category in ('Navigation','Browser'):return 'Pages & menus'
    if category.startswith('Functional / Forms') or category=='Validation':return 'Forms & fields'
    if category.startswith('Functional'):return 'Page features'
    if category in ('Responsive','UI','Assets'):return 'Layout & images'
    if category.startswith('Accessibility'):return 'Accessibility'
    if category.startswith('Performance'):return 'Speed'
    if category.startswith('AI'):return 'AI summary'
    if category in ('Source','Dependencies','Database','Discovery'):return 'Source & coverage'
    return category

def present(check):
    d=dict(check);d['display_title']=TITLES.get(d['title'],d['title'])
    d['display_status']=STATUS.get(d['status'],d['status']);d['display_category']=area(d['category'])
    d['display_module']=(d.get('module_name','')+' · ' if d.get('module_name') else '')+d['module']
    return d
