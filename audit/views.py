import csv,hashlib,io,json,time,uuid,random
from datetime import timedelta
from urllib.parse import urlsplit
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate,login
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required,user_passes_test
from django.contrib.auth.forms import PasswordChangeForm, UserCreationForm
from django.contrib.auth.tokens import default_token_generator
from django.contrib.auth import update_session_auth_hash
from django.db import transaction
from django.db.models import Count,Q
from django.http import HttpResponse,HttpResponseBadRequest,HttpResponseForbidden,StreamingHttpResponse
from django.shortcuts import render,redirect,get_object_or_404
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme, urlsafe_base64_encode
from django.views.decorators.http import require_POST
from django.views.decorators.cache import never_cache
from django.utils.encoding import force_bytes
from django.urls import reverse
from .models import DiscountCode,Customer,Project,Source,Link,Scan,Result,LoginAttempt,YouTubePreview,AccountInvitation,AccountResetToken,AdminActionLog,UserMFA,AccountStatus,CustomerMembership
from .forms import DiscountCodeForm,DiscountCodeReviewForm,SourceForm,AccountForm,ProfileForm,ReviewForm,InvitationForm,PasswordResetForm,MFASetupForm,AccountStatusForm,MembershipForm
from .ingest import extract,uploaded,parameters
from .network import fetch
from .presentation import explain,category_label
from .codes import code_register,register_owner_source_codes,reviewed_commercial_url_count

def projects(user):
    return Project.objects.all() if user.is_staff else Project.objects.filter(customer__members=user).distinct()
def project_for(request,pk): return get_object_or_404(projects(request.user),pk=pk)
def scan_for(request,pk): return get_object_or_404(Scan.objects.filter(project__in=projects(request.user)),pk=pk)
def login_view(request):
    next_url=request.POST.get('next') or request.GET.get('next') or '/'
    if not url_has_allowed_host_and_scheme(next_url,allowed_hosts={request.get_host()},require_https=request.is_secure()): next_url='/'
    if request.user.is_authenticated: return redirect(next_url)
    error=''
    if request.method=='POST':
        username=request.POST.get('username','')[:150]
        key=hashlib.sha256((request.META.get('REMOTE_ADDR','')+'|'+username).encode()).hexdigest()
        attempt,_=LoginAttempt.objects.get_or_create(key=key)
        if attempt.updated<timezone.now()-timedelta(minutes=15): attempt.failures=0
        if attempt.failures>=8: error='Too many attempts. Try again in 15 minutes.'
        else:
            user=authenticate(request,username=username,password=request.POST.get('password',''))
            if user:
                login(request,user); attempt.delete(); return redirect(next_url)
            attempt.failures+=1; attempt.save(); error='Sign-in failed. Check your username and password.'
    return render(request,'audit/login.html',{'error':error,'next_url':next_url})
@login_required
def dashboard(request):
    qs=projects(request.user).select_related('customer').annotate(source_count=Count('sources',distinct=True),scan_count=Count('scans',distinct=True)).order_by('-created')
    latest=Scan.objects.filter(project__in=projects(request.user)).order_by('-created')
    stats=Result.objects.filter(scan__in=latest).values('category').annotate(count=Count('id'))
    customers=Customer.objects.all() if request.user.is_staff else Customer.objects.filter(members=request.user)
    return render(request,'audit/dashboard.html',{'projects':qs,'customers':customers,'scans':latest[:10],'stats':stats,'report_count':latest.count()})
@login_required
@require_POST
def create_project(request):
    customers=Customer.objects.all() if request.user.is_staff else Customer.objects.filter(members=request.user)
    customer=get_object_or_404(customers,pk=request.POST.get('customer'))
    name=request.POST.get('name','').strip()[:160]
    if not name: return HttpResponseBadRequest('Project name required')
    p=Project.objects.create(customer=customer,name=name)
    return redirect('project',pk=p.pk)
@login_required
def project(request,pk):
    p=project_for(request,pk); form=SourceForm(request.POST or None,request.FILES or None)
    if request.method=='POST' and form.is_valid():
        try:
            if p.scans.exists(): raise ValueError('Sources are locked after the first scan to preserve evidence. Use a new project for revised source content; a retest can explicitly check reviewed replacement URLs.')
            d=form.cleaned_data
            if sum(bool(x) for x in (d.get('file'),d.get('retrieve'),d.get('content'))) != 1: raise ValueError('Choose exactly one input: paste, upload, or public retrieval')
            if d.get('file'): rows=uploaded(d['file'])
            elif d.get('retrieve'):
                if not d['original_url']: raise ValueError('Source URL required')
                status,final,chain,body=fetch(d['original_url'],True)
                if status!=200: raise ValueError(f'Public retrieval returned HTTP {status}; no bypass attempted')
                rows=[(d['title'] or final,d['original_url'],body.decode('utf-8',errors='replace'),d['discount_codes'])]
            else: rows=[(d['title'] or 'Pasted source',d['original_url'],d['content'],d['discount_codes'])]
            prepared=[]
            imported_sources=[]
            extraction_notices=[]
            extraction_deadline=time.monotonic()+20
            for title,url,content,codes in rows:
                if not content.strip(): raise ValueError('Every source needs content')
                if len(content)>1_000_000: raise ValueError('Source exceeds size limit')
                prepared.append((title[:200],url,content,codes,extract(content,url,notices=extraction_notices,deadline=extraction_deadline)))
            with transaction.atomic():
                Project.objects.filter(pk=p.pk).update(name=p.name) # SQLite write lock before limit checks
                if p.scans.exists(): raise ValueError('Sources locked: scan already queued')
                if p.sources.count()+len(prepared)>settings.MAX_SOURCES: raise ValueError('Pilot source limit exceeded')
                urls=set(Link.objects.filter(source__project=p).values_list('url',flat=True))
                urls.update(u for row in prepared for u in row[4])
                if len(urls)>settings.MAX_LINKS: raise ValueError('Pilot unique link limit exceeded')
                for title,url,content,codes,links in prepared:
                    source=Source.objects.create(project=p,title=title,original_url=url,content=content,codes=codes)
                    imported_sources.append(source)
                    Link.objects.bulk_create([Link(source=source,url=u,affiliate_parameters=parameters(u)) for u in links])
                registered=register_owner_source_codes(p,imported_sources)
            for notice in extraction_notices: messages.warning(request,notice)
            messages.success(request,f'Imported {len(rows)} source(s); original content and link associations preserved.')
            if registered: messages.info(request,f'Registered {registered} exact discount code(s) as unverified. Record manual evidence before claiming a code works.')
            return redirect('project',pk=p.pk)
        except Exception as exc: form.add_error(None,str(exc)[:500])
    return render(request,'audit/project.html',{'project':p,'form':form,'sources':p.sources.prefetch_related('links'),'scans':p.scans.order_by('-created'),'max_sources':settings.MAX_SOURCES,'max_links':settings.MAX_LINKS,'youtube_preview':YouTubePreview.objects.filter(project=p,user=request.user,expires_at__gt=timezone.now()).order_by('-expires_at').first(),'youtube_import_count':p.sources.exclude(youtube_video_id='').count(),'latest_scan':p.scans.order_by('-created').first(),'discount_codes':p.discount_codes.prefetch_related('sources').order_by('status','code'),'code_form':DiscountCodeForm(project=p),'reviewed_urls':reviewed_commercial_url_count(p),'review_limit':10})
@login_required
@require_POST
def start_scan(request,pk):
    p=project_for(request,pk)
    with transaction.atomic():
        Project.objects.filter(pk=p.pk).update(name=p.name)
        if p.scans.filter(state__in=['queued','running']).exists():
            messages.error(request,'A scan is already in progress.'); return redirect('project',pk=pk)
        if not Link.objects.filter(source__project=p).exists():
            messages.error(request,'Add at least one outbound link.'); return redirect('project',pk=pk)
        completed=p.scans.filter(state='complete').exclude(purpose='inspection').order_by('created')
        baseline=completed.first()
        if p.scans.filter(baseline__isnull=False).exclude(purpose='inspection').exists():
            messages.error(request,'Pilot includes one initial scan and one retest. Create a new project for another engagement.'); return redirect('project',pk=pk)
        approved=request.POST.get('approved')=='on'
        if baseline and not approved:
            messages.error(request,'Confirm that the owner approved corrections before retesting.'); return redirect('project',pk=pk)
        if Scan.objects.filter(state__in=['queued','running']).count()>=10:
            messages.error(request,'Global queue is full; try later.'); return redirect('project',pk=pk)
        use_replacements=bool(baseline and request.POST.get('use_replacements')=='on')
        targets={str(l.pk):l.replacement if use_replacements and l.replacement else l.url for l in Link.objects.filter(source__project=p)}
        scan=Scan.objects.create(project=p,baseline=baseline,corrections_approved=approved,use_replacements=use_replacements,targets=targets)
    return redirect('quick_report',pk=scan.pk)
@login_required
def report(request,pk):
    scan=scan_for(request,pk)
    results=scan.results.select_related('link__source').defer('link__source__content').order_by('link__source_id','link_id')
    category=request.GET.get('category',''); review=request.GET.get('review',''); query=request.GET.get('q','')
    if category: results=results.filter(category=category)
    if review: results=results.filter(manual_status=review)
    if query: results=results.filter(Q(tested_url__icontains=query)|Q(link__source__title__icontains=query)|Q(reason__icontains=query))
    results=list(results)
    for item in results: item.explanation=explain(item)
    outcome_summary=list(scan.results.values('category').annotate(count=Count('id')))
    for outcome in outcome_summary: outcome['label']=category_label(outcome['category'])
    category_choices=[{'value':c,'label':category_label(c)} for c in scan.results.values_list('category',flat=True).distinct()]
    from .branding import customer_report_context
    return render(request,'audit/report.html',{**customer_report_context(scan.project.customer), 'scan':scan,'results':results,'categories':category_choices,'summary':outcome_summary,'destination_mismatches':scan.results.filter(manual_status='wrong_destination').count(),'reviewed':scan.results.exclude(manual_status='unreviewed').count(),'unique_link_count':scan.results.values('link__url').distinct().count(),'codes':scan.project.discount_codes.prefetch_related('sources').order_by('status','code'),'category':category,'review':review,'query':query,'sources':scan.project.sources.all()})
@login_required
def review(request,pk):
    result=get_object_or_404(Result.objects.filter(scan__project__in=projects(request.user)).select_related('link__source','scan'),pk=pk)
    form=ReviewForm(request.POST or None,initial={'manual_status':result.manual_status,'notes':result.notes,'replacement':result.replacement})
    if request.method=='POST' and form.is_valid():
        d=form.cleaned_data
        if d['manual_status'] in ('destination_verified','discount_verified','wrong_destination') and not d['notes'].strip():
            form.add_error('notes','Record the evidence and method used for manual verification.')
            return render(request,'audit/review.html',{'result':result,'form':form,'explanation':explain(result,include_source=True)})
        with transaction.atomic():
            Project.objects.filter(pk=result.scan.project_id).update(name=result.scan.project.name)
            # Review budget is distinct links per engagement, not individual edits.
            reviewed=Link.objects.filter(source__project=result.scan.project).exclude(manual_status='unreviewed').exclude(url=result.link.url).values('url').distinct().count()
            if d['manual_status']!='unreviewed' and reviewed>=10: form.add_error(None,'Pilot manual verification limit is 10 distinct commercial URLs; repeated occurrences of one URL count once.')
            else:
                for obj in (result,result.link):
                    for key,value in d.items(): setattr(obj,key,value)
                    obj.reviewed_by=request.user.username; obj.reviewed_at=timezone.now(); obj.save()
                messages.success(request,'Review saved. No source or external website was changed.')
                return redirect('report',pk=result.scan_id)
    return render(request,'audit/review.html',{'result':result,'form':form,'explanation':explain(result,include_source=True)})
@login_required
def export(request,pk):
    scan=scan_for(request,pk); results=scan.results.select_related('link__source').defer('link__source__content').order_by('link__source_id','link_id')
    if request.GET.get('format')=='html':
        results=list(results)
        for item in results: item.explanation=explain(item)
        downloading=request.GET.get('download')=='1'
        from .branding import customer_report_context
        context={**customer_report_context(scan.project.customer), 'scan':scan,'results':results,'codes':scan.project.discount_codes.prefetch_related('sources').order_by('status','code')}
        if downloading:
            from .branding import embedded_logo_src
            from .legal import legal_texts
            if not context.get('site_branding'):
                context['site_branding_logo_src']=embedded_logo_src()
            context.update(legal_texts())
        response=render(request,'audit/print.html',context)
        if downloading:
            from .branding import branded_report_stem
            response['Content-Disposition']=f'attachment; filename="{branded_report_stem(scan.pk)}.html"'
        response['X-Content-Type-Options']='nosniff'
        return response
    class Echo:
        def write(self,value): return value
    def safe(value):
        text='' if value is None else str(value)
        return "'"+text if text.lstrip().startswith(('=','+','-','@','\t','\r')) else text
    register=json.dumps(code_register(scan.project),ensure_ascii=False)
    def rows():
        writer=csv.writer(Echo())
        yield writer.writerow(['project','customer','source','source_original_url','source_content','discount_codes_unverified','original_link','tested_url','suspected_affiliate_parameters_exact','category','http_status','redirect_chain','final_destination','checked_at_utc','reason','manual_status','notes','proposed_replacement','reviewed_by','reviewed_at','baseline_scan','previous_category','previous_status','plain_assessment','recommended_action','redirect_count','final_destination_affiliate_parameters','discount_code_register_json'])
        sources={s.pk:s for s in scan.project.sources.all()}
        for r in results.iterator(chunk_size=10):
            s=sources[r.link.source_id]
            explanation=explain(r)
            yield writer.writerow([safe(v) for v in [scan.project.name,scan.project.customer.name,s.title,s.original_url,s.content,s.codes,r.link.url,r.tested_url,r.link.affiliate_parameters,r.category,r.status,json.dumps(r.chain),r.final_url,r.checked_at.isoformat(),r.reason,r.manual_status,r.notes,r.replacement,r.reviewed_by,r.reviewed_at,scan.baseline_id,r.previous_category,r.previous_status,explanation["assessment"],explanation["action"],explanation["redirect_count"],explanation["final_parameters"],register]])
    response=StreamingHttpResponse(rows(),content_type='text/csv; charset=utf-8')
    from .branding import branded_report_stem
    response['Content-Disposition']=f'attachment; filename="{branded_report_stem(scan.pk)}.csv"'
    return response

@login_required
def delete_history(request,pk):
    p=project_for(request,pk)
    ids=request.POST.getlist('scans') if request.method=='POST' else request.GET.getlist('scans')
    selection=p.scans.filter(pk__in=[int(x) for x in ids if x.isdigit()])
    if request.method=='POST' and request.POST.get('confirm')=='DELETE':
        if selection.filter(state__in=['queued','running']).exists():
            messages.error(request,'Wait for queued/running scans to finish before deleting.'); return redirect('project',pk=pk)
        count=selection.count(); selection.delete(); messages.success(request,f'Deleted {count} scan histories and their result records. Sources and current review notes remain.'); return redirect('project',pk=pk)
    return render(request,'audit/delete.html',{'project':p,'selection':selection})
@login_required
def profile(request):
    form=ProfileForm(request.POST or None,instance=request.user) if request.POST.get('action')!='password' else ProfileForm(instance=request.user)
    password=PasswordChangeForm(request.user,request.POST if request.POST.get('action')=='password' else None)
    if request.method=='POST':
        if request.POST.get('action')=='password' and password.is_valid():
            user=password.save(); update_session_auth_hash(request,user); messages.success(request,'Password updated.'); return redirect('profile')
        if request.POST.get('action')!='password' and form.is_valid(): form.save(); messages.success(request,'Profile updated.'); return redirect('profile')
    return render(request,'audit/profile.html',{'form':form,'password_form':password})
@login_required
@user_passes_test(lambda u:u.is_staff)
def accounts(request):
    form=AccountForm(request.POST or None)
    if request.method=='POST' and request.POST.get('action')=='customer':
        name=request.POST.get('name','').strip()[:160]
        if name: Customer.objects.create(name=name); messages.success(request,'Customer organization created.')
        return redirect('accounts')
    if request.method=='POST' and form.is_valid():
        if form.cleaned_data['administrator'] and not request.user.is_superuser:
            form.add_error('administrator', 'Only a superuser can create administrator accounts.')
        elif not form.cleaned_data['administrator'] and not form.cleaned_data['customer']:
            form.add_error('customer','Customer accounts require an organization')
        else:
            user=form.save(commit=False); user.is_staff=form.cleaned_data['administrator']; user.save()
            if form.cleaned_data['customer']: form.cleaned_data['customer'].members.add(user)
            messages.success(request,'Account created. Share credentials with the intended customer securely.'); return redirect('accounts')
    return render(request,'audit/accounts.html',{'form':form,'customers':Customer.objects.prefetch_related('members','invitations'),'existing_users':User.objects.order_by('username')[:100]})

@login_required
@require_POST
@never_cache
def issue_password_recovery(request,user_id):
    """Admin-assisted, single-use-on-password-change link. No email is sent."""
    if not request.user.is_staff:
        return HttpResponseForbidden('Only administrators can issue recovery links.')
    target=get_object_or_404(User,pk=user_id)
    if target.is_staff and not request.user.is_superuser:
        return HttpResponseForbidden('Only superusers can issue recovery links for staff accounts.')
    if not target.is_active:
        return HttpResponseBadRequest('Disabled accounts cannot receive recovery links.')
    uid=urlsafe_base64_encode(force_bytes(target.pk))
    token=default_token_generator.make_token(target)
    link=request.build_absolute_uri(reverse('recover_password',kwargs={'uidb64':uid,'token':token}))
    AdminActionLog.objects.create(
        action_type='password_reset_requested', performed_by=request.user,
        target_user=target, details='Administrator issued a manual password recovery link; no email sent.',
    )
    response=render(request,'audit/recovery_link.html',{'target':target,'recovery_link':link})
    response['Referrer-Policy']='no-referrer'
    return response

def health(request): return HttpResponse('ok',content_type='text/plain')

# ==================== INVITATIONS & PASSWORD RESET ====================

def _create_manual_invitation_link(request, customer, email, expiry_days):
    """Create or rotate a private link; never send email or persist link text."""
    if User.objects.filter(email__iexact=email).exists():
        return HttpResponseBadRequest(
            "An account with this email already exists. Manage that account instead."
        )
    with transaction.atomic():
        old = AccountInvitation.objects.select_for_update().filter(
            customer=customer, email__iexact=email
        ).first()
        if old and old.status == 'accepted':
            return HttpResponseBadRequest("This invitation has already been accepted.")
        token = uuid.uuid4()
        now = timezone.now()
        expires_at = now + timedelta(days=expiry_days)
        if old:
            # Rotate the primary-key token in place. All previously issued URLs
            # immediately become invalid; the unique customer/email constraint
            # prevents multiple live invitation records for this recipient.
            AccountInvitation.objects.filter(pk=old.pk).update(
                token=token, email=email, status='pending', invited_by=request.user.username,
                invited_at=now, expires_at=expires_at, accepted_at=None,
            )
        else:
            AccountInvitation.objects.create(
                customer=customer, email=email, token=token,
                invited_by=request.user.username, expires_at=expires_at,
            )
        AdminActionLog.objects.create(
            action_type='invitation_sent', performed_by=request.user,
            target_customer=customer,
            details="Private, manually delivered creator invitation generated; no email was sent.",
        )
    url=request.build_absolute_uri(reverse('accept_invitation',args=[token]))
    response=render(request,'audit/invitation_link.html',{
        'recipient':email,'customer':customer,'invitation_link':url,
        'expiry_days':expiry_days,
    })
    response['Cache-Control']='no-store'
    response['Referrer-Policy']='no-referrer'
    return response


@login_required
@user_passes_test(lambda u:u.is_staff)
@require_POST
@never_cache
def send_invitation(request,customer_id):
    """Issue a private one-use creator signup link, without claiming email delivery."""
    customer=get_object_or_404(Customer,pk=customer_id)
    form=InvitationForm({
        'email':request.POST.get('email',''),
        'customer':str(customer.pk),
        'expires_in_days':request.POST.get('expires_in_days','7'),
    })
    if not form.is_valid():
        return render(request,'audit/invitation_error.html',{'form':form},status=400)
    return _create_manual_invitation_link(
        request, customer, form.cleaned_data['email'],
        form.cleaned_data['expires_in_days'] or 7,
    )


@login_required
@user_passes_test(lambda u:u.is_staff)
@require_POST
@never_cache
def resend_invitation(request,customer_id,token):
    invitation=get_object_or_404(AccountInvitation,customer_id=customer_id,token=token)
    if invitation.status=='accepted':
        return HttpResponseBadRequest("Accepted invitations cannot be reissued.")
    return _create_manual_invitation_link(
        request,invitation.customer,invitation.email,7,
    )


@login_required
@user_passes_test(lambda u:u.is_staff)
@require_POST
def revoke_invitation(request,customer_id,token):
    """Revoke only a pending invitation in its own customer organization."""
    get_object_or_404(AccountInvitation,customer_id=customer_id,token=token)
    updated=AccountInvitation.objects.filter(
        customer_id=customer_id,token=token,status='pending'
    ).update(status='revoked')
    if updated != 1:
        return HttpResponseBadRequest("Invitation not pending or not found.")
    messages.success(request,"Invitation revoked.")
    return redirect('accounts')


def request_password_reset(request):
    """No mail provider or verified reset-token delivery exists in this local pilot."""
    return HttpResponse(
        "Self-service password reset is not available. Ask an administrator to reset "
        "your password securely; signed-in users can change it in Profile.",
        status=503, content_type="text/plain",
    )


@never_cache
def accept_invitation(request,token):
    """Use a manually delivered, expiring link to create one unprivileged account."""
    # A signed-in user must not accidentally create another identity from a
    # bearer invitation. Keep the token out of cached authenticated pages.
    if request.user.is_authenticated:
        response=HttpResponseForbidden("Sign out before accepting an invitation.")
        response['Cache-Control']='no-store'
        response['Referrer-Policy']='no-referrer'
        return response
    invitation=get_object_or_404(AccountInvitation.objects.select_related('customer'),token=token)
    if invitation.status!='pending' or invitation.is_expired:
        response=render(request,'audit/invitation_invalid.html',status=410)
        response['Cache-Control']='no-store'
        response['Referrer-Policy']='no-referrer'
        return response
    form=UserCreationForm(request.POST or None)
    if request.method=='POST' and form.is_valid():
        if User.objects.filter(email__iexact=invitation.email).exists():
            form.add_error(None,"An account with this email already exists.")
        else:
            user=form.save(commit=False)
            user.email=invitation.email
            user.is_staff=False
            user.is_superuser=False
            try:
                with transaction.atomic():
                    invitation.accept_invitation(user)
                    AdminActionLog.objects.create(
                        action_type='user_created',performed_by=None,
                        target_user=user,target_customer=invitation.customer,
                        details="Creator accepted a private invitation and created an account.",
                    )
            except ValueError:
                response=render(request,'audit/invitation_invalid.html',status=410)
                response['Cache-Control']='no-store'
                response['Referrer-Policy']='no-referrer'
                return response
            messages.success(request,"Account created. Sign in with your new credentials.")
            return redirect('login')
    response=render(request,'audit/invitation_accept.html',{
        'form':form,'invitation':invitation,
    })
    response['Cache-Control']='no-store'
    response['Referrer-Policy']='no-referrer'
    return response


@login_required
def setup_mfa(request):
    """Do not claim MFA until a second factor is enforced during login."""
    return HttpResponse("MFA is not implemented or enforced in this pilot.", status=503, content_type="text/plain")


@login_required
def disable_mfa(request):
    """Do not manipulate previously saved MFA metadata without a verified workflow."""
    return HttpResponse("MFA administration is unavailable in this pilot.", status=503, content_type="text/plain")


# ==================== ACCOUNT STATUS MANAGEMENT ====================

@login_required
@user_passes_test(lambda u:u.is_staff)
def manage_account_status(request,user_id):
    """Manage account status (disable, suspend, lock)."""
    user=get_object_or_404(User,pk=user_id)
    if user.is_staff and not request.user.is_superuser:
        return HttpResponseForbidden("Only a superuser can change staff account status.")

    if request.method=='POST':
        form=AccountStatusForm(request.POST,instance=AccountStatus.objects.get_or_create(user=user)[0])
        if form.is_valid():
            status=form.cleaned_data['status']

            if user.pk == request.user.pk and status != "active":
                form.add_error("status", "Administrators cannot disable their own active session.")
                return render(request,"audit/account_status.html",{"form":form,"managed_user":user})
            with transaction.atomic():
                form.save()
                user.is_active = status == "active"
                user.save(update_fields=["is_active"])
                AdminActionLog.objects.create(
                    performed_by=request.user,
                    action_type="user_disabled" if status != "active" else "role_changed",
                    target_user=user,
                    details=f"Account status changed to {status}",
                )
            messages.success(request, f"Account status for {user.username} updated to {status}.")
            return redirect('accounts')
        else:
            messages.error(request,"Form errors. Please check the fields below.")
    else:
        form=AccountStatusForm(instance=AccountStatus.objects.get_or_create(user=user)[0])

    return render(request,'audit/account_status.html',{'form':form,'managed_user':user})

@login_required
@user_passes_test(lambda u:u.is_staff)
def disable_account(request,user_id,reason):
    """Disable an account."""
    user=get_object_or_404(User,pk=user_id)
    if user.pk == request.user.pk:
        return HttpResponseForbidden("Administrators cannot disable their own active session.")
    if user.is_staff and not request.user.is_superuser:
        return HttpResponseForbidden("Only a superuser can disable staff accounts.")

    if request.method=='POST':
        # Log admin action before disabling
        AdminActionLog.objects.create(
            performed_by=request.user,
            action_type='user_disabled',
            target_user=user,
            details=f"Account disabled: {reason}"
        )

        # Disable account
        user.is_active=False
        user.save()

        # Create or update AccountStatus record
        status,created=AccountStatus.objects.get_or_create(user=user)
        status.status='disabled'
        status.disabled_reason=reason
        status.save()

        messages.success(request, f"Account for {user.username} has been disabled.")
        return redirect('accounts')

    return render(request,'audit/disable_account.html',{'user':user,'reason':reason})

# ==================== MEMBERSHIP MANAGEMENT ====================

def _change_customer_membership(customer, user, action, actor):
    """Apply a real membership transition and append both audit trails atomically."""
    with transaction.atomic():
        already_member = customer.members.filter(pk=user.pk).exists()
        if action == 'added' and already_member:
            raise ValueError("This account is already a member.")
        if action == 'removed' and not already_member:
            raise ValueError("This account is not a member.")
        if action not in ('added', 'removed'):
            raise ValueError("Unsupported membership change.")
        if action == 'added':
            customer.members.add(user)
        else:
            customer.members.remove(user)
        CustomerMembership.objects.create(
            customer=customer, user=user, action=action, performed_by=actor,
            details=f"{action.title()} by {actor.username}",
        )
        AdminActionLog.objects.create(
            performed_by=actor, target_user=user, target_customer=customer,
            action_type='membership_added' if action == 'added' else 'membership_removed',
            details=f"{action.title()} {user.username} {'to' if action == 'added' else 'from'} {customer.name}",
        )


@login_required
@user_passes_test(lambda u:u.is_staff)
def manage_membership(request,customer_id):
    """Manage tenant membership using actual membership state, not history rows."""
    customer=get_object_or_404(Customer,pk=customer_id)
    form=MembershipForm(request.POST or None,customer=customer)
    if request.method=='POST' and form.is_valid():
        try:
            _change_customer_membership(
                customer,form.cleaned_data['user'],form.cleaned_data['action'],request.user
            )
        except ValueError as exc:
            form.add_error(None,str(exc))
        else:
            messages.success(request,f"Membership updated for {customer.name}.")
            return redirect('accounts')
    members=customer.members.order_by('username')
    history=customer.membership_history.select_related('user','performed_by')[:25]
    return render(request,'audit/membership_manage.html',{
        'form':form,'customer':customer,'members':members,'history':history,
    })


@login_required
@user_passes_test(lambda u:u.is_staff)
def add_member(request,customer_id):
    """Add only a pre-existing account, recording the event once."""
    customer=get_object_or_404(Customer,pk=customer_id)
    if request.method=='POST':
        username=request.POST.get('username','').strip()
        user=User.objects.filter(username=username).first()
        if user is None:
            messages.error(request,'Account not found. Create the account explicitly first.')
        else:
            try:
                _change_customer_membership(customer,user,'added',request.user)
            except ValueError as exc:
                messages.error(request,str(exc))
            else:
                messages.success(request,f"{user.username} added to {customer.name}.")
        return redirect('accounts')
    return render(request,'audit/add_member.html',{'customer':customer})


@login_required
@user_passes_test(lambda u:u.is_staff)
def remove_member(request,customer_id,user_id):
    """Remove an existing membership and record a real removal event."""
    customer=get_object_or_404(Customer,pk=customer_id)
    user=get_object_or_404(User,pk=user_id)
    if request.method=='POST':
        try:
            _change_customer_membership(customer,user,'removed',request.user)
        except ValueError as exc:
            messages.error(request,str(exc))
        else:
            messages.success(request,f"{user.username} removed from {customer.name}.")
        return redirect('accounts')
    return render(request,'audit/remove_member.html',{'customer':customer,'managed_user':user})


# ==================== ADMIN ACTIONS LOGGING ====================

@login_required
@user_passes_test(lambda u:u.is_staff)
def admin_actions_log(request):
    """View admin action audit trail."""
    action_type=request.GET.get('type','')

    if action_type:
        logs=AdminActionLog.objects.filter(action_type=action_type).order_by('-created_at')[:100]
    else:
        logs=AdminActionLog.objects.order_by('-created_at')[:100]

    return render(request,'audit/admin_actions_log.html',{'logs':logs})

@login_required
@user_passes_test(lambda u:u.is_staff)
def export_admin_logs(request):
    """Export admin action logs to CSV."""
    if request.method=='POST':
        ids=request.POST.getlist('log_ids')
        if ids:
            log_ids=[int(x) for x in ids if x.isdigit()]
            logs=AdminActionLog.objects.filter(pk__in=log_ids)

            # Create export file
            output=io.StringIO()
            writer=csv.writer(output)
            writer.writerow(['ID','Timestamp','Action Type','Performed By','Target User','Target Customer','Details','IP Address'])

            for log in logs:
                writer.writerow([
                    log.pk,
                    log.created_at.strftime('%Y-%m-%d %H:%M:%S'),
                    log.action_type,
                    log.performed_by.username if log.performed_by else 'N/A',
                    log.target_user.username if log.target_user else 'N/A',
                    log.target_customer.name if log.target_customer else 'N/A',
                    log.details[:100],  # Truncate long details
                    log.ip_address or 'N/A'
                ])

            response=HttpResponse(output.getvalue(),content_type='text/csv')
            response['Content-Disposition']="attachment; filename=admin_actions_%s.csv" % timezone.now().strftime("%Y%m%d")
            return response

    logs=AdminActionLog.objects.order_by('-created_at')[:100]
    return render(request,'audit/export_admin_logs.html',{'logs':logs})

# ==================== EXISTING VIEWS (unchanged) ====================

@login_required
@require_POST
@never_cache
def issue_password_recovery(request,user_id):
    """Admin-assisted, single-use-on-password-change link. No email is sent."""
    if not request.user.is_staff:
        return HttpResponseForbidden('Only administrators can issue recovery links.')
    target=get_object_or_404(User,pk=user_id)
    if target.is_staff and not request.user.is_superuser:
        return HttpResponseForbidden('Only superusers can issue recovery links for staff accounts.')
    if not target.is_active:
        return HttpResponseBadRequest('Disabled accounts cannot receive recovery links.')
    uid=urlsafe_base64_encode(force_bytes(target.pk))
    token=default_token_generator.make_token(target)
    link=request.build_absolute_uri(reverse('recover_password',kwargs={'uidb64':uid,'token':token}))
    AdminActionLog.objects.create(
        action_type='password_reset_requested', performed_by=request.user,
        target_user=target, details='Administrator issued a manual password recovery link; no email sent.',
    )
    response=render(request,'audit/recovery_link.html',{'target':target,'recovery_link':link})
    response['Referrer-Policy']='no-referrer'
    return response

def health(request): return HttpResponse('ok',content_type='text/plain')

def code_for(request,pk): return get_object_or_404(DiscountCode.objects.select_related('project').filter(project__in=projects(request.user)),pk=pk)

@login_required
@require_POST
def add_discount_code(request,pk):
    p=project_for(request,pk)
    form=DiscountCodeForm(request.POST,project=p)
    if not form.is_valid():
        for errors in form.errors.values():
            for error in errors: messages.error(request,error)
        return redirect('project',pk=p.pk)
    value=form.cleaned_data['code']; merchant=form.cleaned_data['merchant_url']; source=form.cleaned_data['source']
    try:
        with transaction.atomic():
            Project.objects.filter(pk=p.pk).update(name=p.name) # SQLite write lock before duplicate checks
            record,created=DiscountCode.objects.get_or_create(project=p,code__iexact=value,defaults={'code':value,'merchant_url':merchant})
            if created:
                messages.success(request,f'Registered {value} as unverified. Record manual evidence before claiming it works.')
            else:
                messages.warning(request,f'{value} was already registered for this project; no duplicate was created.')
                if merchant and not record.merchant_url:
                    record.merchant_url=merchant; record.save(update_fields=['merchant_url'])
            if source: record.sources.add(source)
    except IntegrityError:
        messages.error(request,'That code is already registered for this project.')
    return redirect('project',pk=p.pk)

@login_required
def discount_code(request,pk):
    record=code_for(request,pk)
    form=DiscountCodeReviewForm(request.POST or None,initial={'status':record.status,'merchant_url':record.merchant_url,'evidence':record.evidence})
    if request.method=='POST' and form.is_valid():
        with transaction.atomic():
            Project.objects.filter(pk=record.project_id).update(name=record.project.name)
            record.status=form.cleaned_data['status']; record.merchant_url=form.cleaned_data['merchant_url']; record.evidence=form.cleaned_data['evidence']
            if record.status=='unverified': record.reviewed_by=''; record.reviewed_at=None
            else: record.reviewed_by=request.user.username; record.reviewed_at=timezone.now()
            record.save()
        messages.success(request,'Discount code review saved. No checkout, code entry or purchase was performed.')
        return redirect('project',pk=record.project_id)
    return render(request,'audit/discount_code.html',{'code':record,'form':form})

@login_required
@never_cache
def branding_settings(request):
    """Superuser-only database settings, never a shell/environment requirement."""
    if not request.user.is_superuser:
        return HttpResponseForbidden("Only the owner can change site branding.")
    from .models import SiteBranding
    from .forms_branding import SiteBrandingForm
    branding = SiteBranding.objects.filter(pk=1).first() or SiteBranding(pk=1)
    if request.method == "POST" and request.POST.get("action") in ("upload_logo", "remove_logo"):
        if request.POST.get("action") == "upload_logo":
            from .logo_validation import validate_logo_png, MAX_BYTES
            from django.core.exceptions import ValidationError
            uploaded = request.FILES.get("logo")
            if not uploaded or uploaded.size > MAX_BYTES:
                return HttpResponseBadRequest("Choose a PNG logo no larger than 96 KB.")
            try:
                data = validate_logo_png(uploaded.read(MAX_BYTES + 1))
            except ValidationError as exc:
                return HttpResponseBadRequest("; ".join(exc.messages))
        else:
            data = b""
        with transaction.atomic():
            branding.logo_png = data
            branding.save()
            AdminActionLog.objects.create(
                action_type="settings_changed", performed_by=request.user,
                details="Installation branding logo uploaded." if data else "Installation branding logo removed.",
            )
        messages.success(request, "Branding logo updated.")
        return redirect("branding_settings")
    form = SiteBrandingForm(request.POST or None, instance=branding)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            form.save()
            AdminActionLog.objects.create(
                action_type="settings_changed", performed_by=request.user,
                details="White-label presentation settings updated; no secrets or customer records changed."
            )
        messages.success(request, "Branding updated.")
        return redirect("branding_settings")
    return render(request, "audit/branding_settings.html", {"form": form})

def branding_logo(request):
    """Serve approved same-origin raster bytes with an immutable content type."""
    from .models import SiteBranding
    from django.http import HttpResponseNotFound
    image = SiteBranding.objects.filter(pk=1).values_list("logo_png", flat=True).first()
    if not image:
        return HttpResponseNotFound("No configured logo.")
    response = HttpResponse(bytes(image), content_type="image/png")
    response["Cache-Control"] = "no-store"
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return response

def legal_notices(request):
    """Public legal and upstream license disclosures, independent of branding."""
    from .legal import legal_texts
    return render(request, "audit/legal_notices.html", legal_texts())

@login_required
@never_cache
def customer_report_branding(request, customer_id):
    """Superuser-only control; customers cannot edit each other's branding."""
    if not request.user.is_superuser:
        return HttpResponseForbidden("Only the owner can configure customer report branding.")
    from .models import CustomerBranding
    from .forms_branding import CustomerBrandingForm
    customer=get_object_or_404(Customer, pk=customer_id)
    existing=CustomerBranding.objects.filter(customer=customer).first()
    if request.method == "POST" and request.POST.get("action") == "reset":
        with transaction.atomic():
            deleted,_=CustomerBranding.objects.filter(customer=customer).delete()
            if deleted:
                AdminActionLog.objects.create(
                    action_type="settings_changed", performed_by=request.user,
                    target_customer=customer,
                    details="Customer report branding reset to installation defaults.",
                )
        return redirect("customer_report_branding", customer_id=customer.pk)
    initial={} if existing else {
        "product_name":customer.name + " Audit",
        "organization_name":customer.name,
    }
    form=CustomerBrandingForm(request.POST or None, instance=existing, initial=initial)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            record=form.save(commit=False)
            record.customer=customer
            record.save()
            AdminActionLog.objects.create(
                action_type="settings_changed", performed_by=request.user,
                target_customer=customer,
                details="Customer report branding updated without changing source data.",
            )
        return redirect("customer_report_branding", customer_id=customer.pk)
    return render(request,"audit/customer_report_branding.html",{
        "customer":customer,"form":form,"has_custom_brand":bool(existing),
    })
