"""Gestión de empresas, convenios y supervisores (RF03, HU11).

Matriz RBAC (9.2): Secretaría crea/consulta/modifica; Jefe de Carrera solo consulta; el resto sin acceso.
"""
from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from apps.alertas_dashboard.services import actor_usuario, registrar_evento
from apps.usuarios_rbac.decorators import rol_requerido
from apps.usuarios_rbac.models import Rol

from .forms import ConvenioForm, EmpresaForm, SupervisorForm
from .models import Convenio, Empresa, SupervisorEmpresarial

LECTURA = (Rol.SECRETARIA, Rol.JEFE_CARRERA)
ESCRITURA = (Rol.SECRETARIA,)


@rol_requerido(*LECTURA)
def empresas(request):
    return render(request, 'convenios/empresas.html', {'empresas': Empresa.objects.all()})


@rol_requerido(*LECTURA)
def convenios(request):
    lista = Convenio.objects.select_related('empresa')
    return render(request, 'convenios/convenios.html', {'convenios': lista})


@rol_requerido(*LECTURA)
def supervisores(request):
    lista = SupervisorEmpresarial.objects.select_related('empresa')
    return render(request, 'convenios/supervisores.html', {'supervisores': lista})


def _guardar(request, formulario_clase, instancia, titulo, evento, volver):
    formulario = formulario_clase(request.POST or None, instance=instancia)
    if request.method == 'POST' and formulario.is_valid():
        with transaction.atomic():
            objeto = formulario.save()
        registrar_evento(
            evento,
            actor=actor_usuario(request.user, request),
            detalle={'modelo': objeto._meta.db_table, 'id': objeto.pk,
                     'operacion': 'modificacion' if instancia else 'creacion',
                     'campos': sorted(formulario.changed_data)},
        )
        messages.success(request, f'{titulo}: datos guardados correctamente.')
        return redirect(volver)
    if request.method == 'POST':
        messages.error(request, 'Revise los campos marcados en rojo.')
    return render(request, 'comun/formulario.html', {
        'formulario': formulario, 'titulo': titulo, 'volver': volver,
    }, status=400 if request.method == 'POST' else 200)


@rol_requerido(*ESCRITURA)
def empresa_form(request, id_empresa=None):
    instancia = get_object_or_404(Empresa, pk=id_empresa) if id_empresa else None
    titulo = 'Editar empresa' if instancia else 'Nueva empresa'
    return _guardar(request, EmpresaForm, instancia, titulo, 'EMPRESA_GUARDADA', 'convenios:empresas')


@rol_requerido(*ESCRITURA)
def convenio_form(request, id_convenio=None):
    instancia = get_object_or_404(Convenio, pk=id_convenio) if id_convenio else None
    titulo = 'Editar convenio' if instancia else 'Nuevo convenio'
    return _guardar(request, ConvenioForm, instancia, titulo, 'CONVENIO_GUARDADO', 'convenios:convenios')


@rol_requerido(*ESCRITURA)
def supervisor_form(request, id_supervisor=None):
    instancia = get_object_or_404(SupervisorEmpresarial, pk=id_supervisor) if id_supervisor else None
    titulo = 'Editar supervisor empresarial' if instancia else 'Nuevo supervisor empresarial'
    return _guardar(request, SupervisorForm, instancia, titulo, 'SUPERVISOR_GUARDADO', 'convenios:supervisores')
